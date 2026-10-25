"""Persistence for the isolated Stage 1 OCR evidence path.

This module writes only the additive v14 ``ocr_*`` and ``analysis_completeness``
tables. It never writes native text spans, drawing identities, relationship
graphs, rule evaluations or findings.

Cache identity covers source, page, region, render, geometry, preprocessing,
engine and model versions. Completed work is reusable; interrupted work is
never recorded as successfully completed.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .ocr_engine import OcrLine, OcrResult
from .ocr_evidence import (
    AMBIGUOUS,
    APPLICABILITY_NOT_EVALUATED,
    ENGINEERING_NOT_EVALUATED,
    IDENTITY_AMBIGUOUS,
    IDENTITY_INSUFFICIENT,
    IDENTITY_NOT_APPLICABLE,
    IDENTITY_NOT_EVALUATED,
    IDENTITY_RESOLVED,
    IDENTITY_UNRESOLVED,
    OBSERVED,
    PAGE_FULLY_ANALYZED,
    PAGE_PARTIALLY_ANALYZED,
    PAGE_UNREAD,
    REGION_COMPLETED,
    REGION_FAILED,
    REGION_INSPECTED_NO_TEXT,
    REGION_NO_TEXT,
    REGION_PENDING,
    REGION_RUNNING,
    REGION_SKIPPED,
    REGION_UNREAD,
    AnalysisCompleteness,
    OcrObservation,
    RegionReadStatus,
    compute_completeness,
    make_observation_id,
)
from .storage import Database, utcnow

OCR_RUN_RUNNING = "running"
OCR_RUN_COMPLETED = "completed"
OCR_RUN_FAILED = "failed"
OCR_RUN_INTERRUPTED = "interrupted"
OCR_RUN_EMPTY = "empty"

COVERAGE_PASS_RUNNING = "running"
COVERAGE_PASS_COMPLETED = "completed"
COVERAGE_PASS_INTERRUPTED = "interrupted"
COVERAGE_PASS_FAILED = "failed"

TERMINAL_REGION_STATUSES = (
    REGION_COMPLETED,
    REGION_FAILED,
    REGION_UNREAD,
    REGION_SKIPPED,
    REGION_INSPECTED_NO_TEXT,
    REGION_NO_TEXT,
)

INSPECTION_NOT_INSPECTED = "not_inspected"
INSPECTION_BLANK = "inspected_no_text"
INSPECTION_CONTENT_NO_TEXT = "content_no_text"
INSPECTION_TEXT = "text_present"
INSPECTION_OCR_FAILED = "ocr_failed"
INSPECTION_OCR_INCOMPLETE = "ocr_incomplete"
INSPECTION_STATUSES = (
    INSPECTION_NOT_INSPECTED,
    INSPECTION_BLANK,
    INSPECTION_CONTENT_NO_TEXT,
    INSPECTION_TEXT,
    INSPECTION_OCR_FAILED,
    INSPECTION_OCR_INCOMPLETE,
)

OCr_HYPOTHESIS_CANDIDATE = "candidate"
OCR_HYPOTHESIS_AMBIGUOUS = AMBIGUOUS
OCR_HYPOTHESIS_ACCEPTED = "accepted"
OCR_HYPOTHESIS_REJECTED = "rejected"


class OcrStoreError(RuntimeError):
    """A persistence invariant failed; the caller must not treat it as success."""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest().upper()


def _stable_key(prefix: str, *parts: Any) -> str:
    return prefix + _sha256_text(_canonical_json(parts))[:40]


def _round_bbox(bbox: Sequence[float]) -> list[float]:
    return [round(float(v), 4) for v in bbox]


def bbox_hash(bbox: Sequence[float]) -> str:
    return _sha256_text(_canonical_json({"bbox": _round_bbox(bbox)}))


def region_id_for(page_uid: str, region_key: str) -> str:
    """Stable region identity across re-runs of the same region."""

    return _stable_key("ocrr-", page_uid, region_key)


def generation_id_for(
    *,
    analysis_run_id: str,
    page_uid: str,
    source_file_sha256: str,
    plan_signature: str,
    engine: str,
    engine_version: str,
    manifest_id: str,
    model_sha256: str,
    renderer_version: str = "",
) -> str:
    """Stable identity for one analysis run's active OCR plan/generation.

    A restart of the same analysis run with the same plan and engine/model
    generation reuses the same identity (and therefore resumable region rows).
    A changed plan, preprocessing, renderer generation, model or analysis run
    produces a distinct identity, so superseded work stays auditable but is
    never counted toward the current run.
    """

    return _stable_key(
        "ocrg-",
        str(analysis_run_id),
        str(page_uid),
        str(source_file_sha256),
        str(plan_signature),
        str(engine),
        str(engine_version),
        str(manifest_id),
        str(model_sha256),
        str(renderer_version),
    )


def storage_region_key(base_region_key: str, generation_id: str) -> str:
    """Region key scoped to one generation, compatible with the v14 unique key.

    The historical table keeps ``UNIQUE(page_uid, region_key)``. A generation
    suffix lets a new plan coexist with superseded rows without deleting or
    rewriting historical evidence. An empty generation preserves the legacy
    Stage 1 key exactly.
    """

    if not generation_id:
        return str(base_region_key)
    return f"{base_region_key}#{generation_id}"


def line_key_for(
    region_id: str,
    line: OcrLine,
    *,
    model_sha256: str,
    preprocessing_version: str,
    render_id: str,
) -> str:
    """Idempotency key for one raw OCR line.

    Repeating the same operation (including after a restart) updates the same
    row instead of creating a duplicate observation. A model, preprocessing or
    render change produces a distinct observation, preserving provenance.
    """

    return _stable_key(
        "ocrl-",
        region_id,
        line.line_index,
        line.raw_text,
        _round_bbox(line.bbox),
        model_sha256,
        preprocessing_version,
        render_id,
    )


def ocr_cache_key(
    *,
    source_file_sha256: str,
    page_uid: str,
    region_key: str,
    bbox: Sequence[float],
    rotation: int,
    dpi: float,
    preprocessing: str,
    preprocessing_version: str,
    engine: str,
    engine_version: str,
    manifest_id: str,
    model_sha256: str,
    params_hash: str = "",
    render_id: str = "",
    deskew_degrees: float = 0.0,
) -> str:
    """Complete cache identity for one OCR region/rendering.

    Every component that can change recognized text is part of the key. A
    source, region, render, preprocessing, engine or model change therefore
    misses the old cache entry rather than silently reusing stale evidence.
    """

    payload = {
        "source_file_sha256": str(source_file_sha256),
        "page_uid": str(page_uid),
        "region_key": str(region_key),
        "bbox": _round_bbox(bbox),
        "rotation": int(rotation) % 360,
        "dpi": round(float(dpi), 3),
        "preprocessing": str(preprocessing),
        "preprocessing_version": str(preprocessing_version),
        "engine": str(engine),
        "engine_version": str(engine_version),
        "manifest_id": str(manifest_id),
        "model_sha256": str(model_sha256),
        "params_hash": str(params_hash),
        "render_id": str(render_id),
    }
    # Preserve every existing warm-cache key for an ordinary (non-deskew) pass;
    # only a deskewed render adds the extra transform component.
    if float(deskew_degrees or 0.0):
        payload["deskew_degrees"] = round(float(deskew_degrees), 3)
    return "ocrk-" + _sha256_text(_canonical_json(payload))[:48]


@dataclass(frozen=True)
class CachedOcrResult:
    cache_key: str
    result: OcrResult
    result_hash: str
    hit_count: int
    created_at: str
    last_used_at: str


class OcrStore:
    """Thin, transactional persistence over the existing :class:`Database`."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # -- runs --------------------------------------------------------------
    def start_run(
        self,
        *,
        page_uid: str,
        source_file_sha256: str,
        engine: str,
        engine_version: str,
        manifest_id: str,
        model_sha256: str,
        analysis_run_id: str | None = None,
        generation_id: str = "",
    ) -> str:
        run_id = "ocr-" + uuid.uuid4().hex
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO ocr_runs(run_id, analysis_run_id, page_uid, "
                "source_file_sha256, engine, engine_version, manifest_id, "
                "model_sha256, generation_id, status, started_at, region_count, line_count) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,0,0)",
                (
                    run_id,
                    analysis_run_id,
                    page_uid,
                    source_file_sha256,
                    engine,
                    engine_version,
                    manifest_id,
                    model_sha256,
                    generation_id,
                    OCR_RUN_RUNNING,
                    now,
                ),
            )
        return run_id

    def finish_run(
        self,
        run_id: str,
        *,
        status: str = OCR_RUN_COMPLETED,
        error: str | None = None,
    ) -> None:
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE ocr_runs SET status = ?, completed_at = ?, "
                "error = COALESCE(?, error), "
                "region_count = (SELECT COUNT(*) FROM ocr_regions WHERE run_id = ?), "
                "line_count = (SELECT COUNT(*) FROM ocr_lines WHERE region_id IN "
                "(SELECT region_id FROM ocr_regions WHERE run_id = ?)) "
                "WHERE run_id = ?",
                (status, now, error, run_id, run_id, run_id),
            )

    def get_run(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM ocr_runs WHERE run_id = ?", (run_id,)
        ).fetchone()

    # -- coverage passes ---------------------------------------------------
    def start_coverage_pass(
        self,
        *,
        analysis_run_id: str,
        feature_enabled: bool,
        policy_version: str = "",
    ) -> str:
        """Create a new coverage pass for one analysis-run processing attempt.

        Every re-index/re-analysis invocation that has work to do gets its own
        pass id. Coverage rows from an earlier pass stay in the pass-history
        table and can never be presented as the current pass's result.
        """

        pass_id = "covpass-" + uuid.uuid4().hex
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO analysis_run_passes(analysis_run_id, pass_id, "
                "feature_enabled, policy_version, status, started_at, "
                "pages_evaluated) VALUES(?,?,?,?,?,?,0)",
                (
                    str(analysis_run_id),
                    pass_id,
                    1 if feature_enabled else 0,
                    str(policy_version),
                    COVERAGE_PASS_RUNNING,
                    now,
                ),
            )
        return pass_id

    def finish_coverage_pass(
        self, pass_id: str, *, status: str = COVERAGE_PASS_COMPLETED
    ) -> None:
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE analysis_run_passes SET status = ?, completed_at = ?, "
                "pages_evaluated = (SELECT COUNT(*) FROM "
                "analysis_run_pass_completeness WHERE pass_id = ?) "
                "WHERE pass_id = ?",
                (str(status), now, str(pass_id), str(pass_id)),
            )

    def get_coverage_pass(self, pass_id: str):
        return self.db.conn.execute(
            "SELECT * FROM analysis_run_passes WHERE pass_id = ?", (str(pass_id),)
        ).fetchone()

    def latest_coverage_pass(self, analysis_run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM analysis_run_passes WHERE analysis_run_id = ? "
            "ORDER BY started_at DESC, rowid DESC LIMIT 1",
            (str(analysis_run_id),),
        ).fetchone()

    # -- regions -----------------------------------------------------------
    def upsert_region(
        self,
        *,
        run_id: str,
        page_uid: str,
        source_file_sha256: str,
        region_key: str,
        role: str,
        clip: Sequence[float],
        bbox: Sequence[float],
        rotation: int,
        dpi: float,
        preprocessing: str,
        preprocessing_version: str,
        render_id: str,
        status: str = REGION_PENDING,
        generation_id: str = "",
        deskew_degrees: float = 0.0,
        inspection_status: str = INSPECTION_NOT_INSPECTED,
        inspection_json: str | None = None,
    ) -> str:
        region_id = region_id_for(page_uid, region_key)
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO ocr_regions(region_id, run_id, page_uid, "
                "source_file_sha256, region_key, role, clip_json, bbox_json, "
                "rotation, deskew_degrees, dpi, preprocessing, preprocessing_version, render_id, "
                "generation_id, inspection_status, inspection_json, status, attempts, created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?) "
                "ON CONFLICT(region_id) DO UPDATE SET "
                "run_id=excluded.run_id, source_file_sha256=excluded.source_file_sha256, "
                "role=excluded.role, clip_json=excluded.clip_json, "
                "bbox_json=excluded.bbox_json, rotation=excluded.rotation, "
                "deskew_degrees=excluded.deskew_degrees, "
                "dpi=excluded.dpi, preprocessing=excluded.preprocessing, "
                "preprocessing_version=excluded.preprocessing_version, "
                "render_id=excluded.render_id, generation_id=excluded.generation_id, "
                "inspection_status=excluded.inspection_status, "
                "inspection_json=COALESCE(excluded.inspection_json, ocr_regions.inspection_json), "
                "status=excluded.status, "
                "attempts=ocr_regions.attempts + 1, error=NULL, completed_at=NULL",
                (
                    region_id,
                    run_id,
                    page_uid,
                    source_file_sha256,
                    region_key,
                    role,
                    _canonical_json(list(clip)),
                    _canonical_json(_round_bbox(bbox)),
                    int(rotation) % 360,
                    float(deskew_degrees or 0.0),
                    float(dpi),
                    str(preprocessing),
                    str(preprocessing_version),
                    str(render_id),
                    str(generation_id),
                    str(inspection_status),
                    inspection_json,
                    status,
                    now,
                ),
            )
        return region_id

    def mark_region(
        self,
        region_id: str,
        *,
        status: str,
        error: str | None = None,
        result_hash: str | None = None,
        inspection_status: str | None = None,
        inspection_json: str | None = None,
    ) -> None:
        now = utcnow()
        terminal = status in TERMINAL_REGION_STATUSES
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE ocr_regions SET status = ?, error = ?, "
                "result_hash = COALESCE(?, result_hash), "
                "inspection_status = COALESCE(?, inspection_status), "
                "inspection_json = COALESCE(?, inspection_json), "
                "attempts = attempts + 1, completed_at = ? WHERE region_id = ?",
                (
                    status,
                    error,
                    result_hash,
                    inspection_status,
                    inspection_json,
                    now if terminal else None,
                    region_id,
                ),
            )

    def get_regions(
        self,
        *,
        run_id: str | None = None,
        page_uid: str | None = None,
        generation_id: str | None = None,
    ):
        clauses: list[str] = []
        args: list[Any] = []
        if run_id is not None:
            clauses.append("run_id = ?")
            args.append(run_id)
        if page_uid is not None:
            clauses.append("page_uid = ?")
            args.append(page_uid)
        if generation_id is not None:
            clauses.append("generation_id = ?")
            args.append(generation_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.conn.execute(
            "SELECT * FROM ocr_regions" + where + " ORDER BY role, region_id", args
        ).fetchall()

    # -- results / lines ---------------------------------------------------
    def save_result(
        self,
        run_id: str,
        result: OcrResult,
        *,
        region_key: str,
        role: str,
        allow_empty: bool = False,
        empty_status: str = REGION_UNREAD,
        inspection_status: str = INSPECTION_NOT_INSPECTED,
        inspection_json: str | None = None,
    ) -> str:
        """Persist one result idempotently and return its result hash.

        A result with no recognized lines leaves the region ``unread`` (unless
        the caller explicitly declares an intentionally blank region) or, for a
        region the local pre-check saw as content-bearing, ``no_text``. It is
        never recorded as a successful clean read.
        """

        region_id = region_id_for(result.page_uid, region_key)
        result_json = _canonical_json(result.to_dict())
        result_hash = _sha256_text(result_json)
        if result.lines or allow_empty:
            region_status = REGION_COMPLETED
            region_error = None
        else:
            region_status = (
                empty_status
                if empty_status in (REGION_UNREAD, REGION_NO_TEXT)
                else REGION_UNREAD
            )
            region_error = "OCR produced no text"
        now = utcnow()
        with self.db.transaction() as cur:
            row = cur.execute(
                "SELECT region_id, page_uid FROM ocr_regions WHERE region_id = ?",
                (region_id,),
            ).fetchone()
            if row is None:
                raise OcrStoreError(
                    f"OCR region {region_key!r} was not registered before saving a result"
                )
            if str(row["page_uid"]) != str(result.page_uid):
                raise OcrStoreError(
                    "OCR result page does not match the stored region page"
                )
            cur.execute(
                "UPDATE ocr_regions SET status = ?, error = ?, result_hash = ?, "
                "inspection_status = ?, "
                "inspection_json = COALESCE(?, inspection_json), "
                "completed_at = ? WHERE region_id = ?",
                (
                    region_status,
                    region_error,
                    result_hash,
                    str(inspection_status),
                    inspection_json,
                    now,
                    region_id,
                ),
            )
            for line in result.lines:
                key = line_key_for(
                    region_id,
                    line,
                    model_sha256=result.model_sha256,
                    preprocessing_version=result.preprocessing_version,
                    render_id=result.render_id,
                )
                cur.execute(
                    "INSERT INTO ocr_lines(region_id, page_uid, source_file_sha256, "
                    "line_key, line_index, raw_text, normalized_text, polygon_json, "
                    "bbox_json, pixel_polygon_json, confidence, orientation, "
                    "orientation_confidence, engine, engine_version, model_id, "
                    "model_sha256, manifest_id, preprocessing, preprocessing_version, "
                    "render_id, status, parent_observation_id, created_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(region_id, line_key) DO UPDATE SET "
                    "confidence=excluded.confidence, status=excluded.status, "
                    "model_id=excluded.model_id, manifest_id=excluded.manifest_id",
                    (
                        region_id,
                        result.page_uid,
                        result.source_file_sha256,
                        key,
                        int(line.line_index),
                        line.raw_text,
                        line.normalized_text,
                        _canonical_json([list(p) for p in line.polygon]),
                        _canonical_json(_round_bbox(line.bbox)),
                        _canonical_json([list(p) for p in line.pixel_polygon]),
                        float(line.confidence),
                        int(line.orientation),
                        None,
                        result.engine,
                        result.engine_version,
                        result.model_id,
                        result.model_sha256,
                        result.manifest_id,
                        result.preprocessing,
                        result.preprocessing_version,
                        result.render_id,
                        OBSERVED,
                        line.parent_observation_id,
                        now,
                    ),
                )
            cur.execute(
                "UPDATE ocr_runs SET region_count = (SELECT COUNT(*) FROM ocr_regions "
                "WHERE run_id = ?), line_count = (SELECT COUNT(*) FROM ocr_lines "
                "WHERE region_id IN (SELECT region_id FROM ocr_regions WHERE run_id = ?)) "
                "WHERE run_id = ?",
                (run_id, run_id, run_id),
            )
            cur.execute(
                "UPDATE ocr_runs SET "
                "status = CASE WHEN EXISTS (SELECT 1 FROM ocr_regions "
                "WHERE run_id = ? AND status IN (?, ?)) THEN ? ELSE ? END, "
                "completed_at = CASE WHEN EXISTS (SELECT 1 FROM ocr_regions "
                "WHERE run_id = ? AND status IN (?, ?)) THEN completed_at ELSE ? END "
                "WHERE run_id = ?",
                (
                    run_id,
                    REGION_PENDING,
                    REGION_RUNNING,
                    OCR_RUN_RUNNING,
                    OCR_RUN_COMPLETED,
                    run_id,
                    REGION_PENDING,
                    REGION_RUNNING,
                    now,
                    run_id,
                ),
            )
        return result_hash

    def get_lines(self, region_id: str):
        return self.db.conn.execute(
            "SELECT * FROM ocr_lines WHERE region_id = ? ORDER BY line_index",
            (region_id,),
        ).fetchall()

    def get_observations(
        self,
        *,
        page_uid: str | None = None,
        region_id: str | None = None,
        generation_id: str | None = None,
        analysis_run_id: str | None = None,
        include_invalidated: bool = False,
    ) -> tuple[OcrObservation, ...]:
        """Return current-valid OCR observations under an explicit scope.

        Engineering consumers must name the run/generation (or a single
        region). An unscoped page-level query used to return every historical
        generation, failed region and unrelated run as if it were current
        evidence. That is now refused. A deliberate audit query may pass
        ``include_invalidated=True`` to include superseded/failed-region rows.
        """

        if not (region_id or generation_id or analysis_run_id):
            raise OcrStoreError(
                "get_observations requires an explicit region_id, generation_id "
                "or analysis_run_id scope"
            )
        clauses: list[str] = []
        args: list[Any] = []
        if page_uid is not None:
            clauses.append("l.page_uid = ?")
            args.append(page_uid)
        if region_id is not None:
            clauses.append("l.region_id = ?")
            args.append(region_id)
        if generation_id is not None:
            clauses.append("r.generation_id = ?")
            args.append(generation_id)
        if analysis_run_id is not None:
            clauses.append(
                "r.run_id IN (SELECT run_id FROM ocr_runs WHERE analysis_run_id = ?)"
            )
            args.append(analysis_run_id)
        if not include_invalidated:
            # A failed (or superseded) region is historical audit evidence, not
            # current valid evidence for identity/reference/finding admission.
            clauses.append("r.status = ?")
            args.append(REGION_COMPLETED)
            clauses.append("l.status NOT IN (?, ?)")
            args.extend(("rejected", "unread"))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self.db.conn.execute(
            "SELECT l.*, r.region_key, r.role, r.generation_id AS region_generation_id, "
            "p.page_index FROM ocr_lines l "
            "JOIN ocr_regions r ON r.region_id = l.region_id "
            "LEFT JOIN pages p ON p.page_uid = l.page_uid"
            + where
            + " ORDER BY l.page_uid, l.region_id, l.line_index",
            args,
        ).fetchall()
        return tuple(self._row_to_observation(row) for row in rows)

    @staticmethod
    def _row_to_observation(row: Any) -> OcrObservation:
        observation_id = make_observation_id(
            source_file_sha256=str(row["source_file_sha256"]),
            page_uid=str(row["page_uid"]),
            region_id=str(row["region_id"]),
            line_index=int(row["line_index"]),
            raw_text=str(row["raw_text"]),
            model_sha256=str(row["model_sha256"]),
            render_id=str(row["render_id"]),
        )
        return OcrObservation(
            observation_id=observation_id,
            source_file_sha256=str(row["source_file_sha256"]),
            page_uid=str(row["page_uid"]),
            page_index=row["page_index"],
            region_id=str(row["region_id"]),
            region_key=str(row["region_key"]),
            role=str(row["role"]),
            raw_text=str(row["raw_text"]),
            normalized_text=str(row["normalized_text"] or ""),
            polygon=tuple(tuple(float(v) for v in p) for p in json.loads(row["polygon_json"])),
            bbox=tuple(float(v) for v in json.loads(row["bbox_json"])),
            pixel_polygon=tuple(
                tuple(float(v) for v in p) for p in json.loads(row["pixel_polygon_json"])
            ),
            confidence=float(row["confidence"]),
            engine=str(row["engine"]),
            engine_version=str(row["engine_version"]),
            model_id=str(row["model_id"]),
            model_sha256=str(row["model_sha256"]),
            manifest_id=str(row["manifest_id"]),
            preprocessing=str(row["preprocessing"]),
            preprocessing_version=str(row["preprocessing_version"]),
            render_id=str(row["render_id"]),
            line_index=int(row["line_index"]),
            orientation=int(row["orientation"]),
            status=str(row["status"]),
            parent_observation_id=row["parent_observation_id"],
        )

    # -- hypotheses --------------------------------------------------------
    def add_hypothesis(
        self,
        *,
        region_id: str,
        kind: str,
        raw_text: str,
        alternatives: Sequence[str],
        normalized_value: str | None = None,
        confidence: float | None = None,
        status: str = OCr_HYPOTHESIS_CANDIDATE,
        reason: str | None = None,
        line_key: str | None = None,
    ) -> int:
        now = utcnow()
        line_id = None
        if line_key is not None:
            row = self.db.conn.execute(
                "SELECT line_id FROM ocr_lines WHERE region_id = ? AND line_key = ?",
                (region_id, line_key),
            ).fetchone()
            line_id = int(row["line_id"]) if row else None
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO ocr_hypotheses(region_id, line_id, kind, raw_text, "
                "normalized_value, alternatives_json, confidence, status, reason, created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    region_id,
                    line_id,
                    kind,
                    raw_text,
                    normalized_value,
                    _canonical_json(list(alternatives)),
                    confidence,
                    status,
                    reason,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_hypotheses(self, region_id: str):
        return self.db.conn.execute(
            "SELECT * FROM ocr_hypotheses WHERE region_id = ? ORDER BY hypothesis_id",
            (region_id,),
        ).fetchall()

    # -- cache -------------------------------------------------------------
    def cache_get(self, cache_key: str) -> CachedOcrResult | None:
        row = self.db.conn.execute(
            "SELECT * FROM ocr_cache WHERE cache_key = ?", (cache_key,)
        ).fetchone()
        if row is None:
            return None
        result_json = str(row["result_json"])
        actual_hash = _sha256_text(result_json)
        if actual_hash != str(row["result_hash"]):
            raise OcrStoreError(
                f"OCR cache entry {cache_key} failed its result hash check"
            )
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE ocr_cache SET last_used_at = ?, hit_count = hit_count + 1 "
                "WHERE cache_key = ?",
                (now, cache_key),
            )
        result = OcrResult.from_dict(json.loads(result_json))
        return CachedOcrResult(
            cache_key=cache_key,
            result=result,
            result_hash=actual_hash,
            hit_count=int(row["hit_count"]) + 1,
            created_at=str(row["created_at"]),
            last_used_at=now,
        )

    def cache_put(
        self,
        cache_key: str,
        result: OcrResult,
        *,
        source_file_sha256: str,
        page_uid: str,
        region_key: str,
        bbox: Sequence[float],
        rotation: int,
        dpi: float,
        preprocessing: str,
        preprocessing_version: str,
        engine: str,
        engine_version: str,
        manifest_id: str,
        model_sha256: str,
        params_hash: str = "",
    ) -> str:
        result_json = _canonical_json(result.to_dict())
        result_hash = _sha256_text(result_json)
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO ocr_cache(cache_key, source_file_sha256, page_uid, "
                "region_key, bbox_hash, rotation, dpi, preprocessing, "
                "preprocessing_version, engine, engine_version, manifest_id, "
                "model_sha256, params_hash, result_json, result_hash, created_at, "
                "last_used_at, hit_count) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0) "
                "ON CONFLICT(cache_key) DO UPDATE SET "
                "result_json=excluded.result_json, result_hash=excluded.result_hash, "
                "last_used_at=excluded.last_used_at, params_hash=excluded.params_hash",
                (
                    cache_key,
                    source_file_sha256,
                    page_uid,
                    region_key,
                    bbox_hash(bbox),
                    int(rotation) % 360,
                    float(dpi),
                    preprocessing,
                    preprocessing_version,
                    engine,
                    engine_version,
                    manifest_id,
                    model_sha256,
                    params_hash,
                    result_json,
                    result_hash,
                    now,
                    now,
                ),
            )
        return result_hash

    def cache_delete(self, cache_key: str) -> None:
        with self.db.transaction() as cur:
            cur.execute("DELETE FROM ocr_cache WHERE cache_key = ?", (cache_key,))

    def cache_count(self) -> int:
        row = self.db.conn.execute("SELECT COUNT(*) FROM ocr_cache").fetchone()
        return int(row[0]) if row else 0

    # -- completeness ------------------------------------------------------
    def record_completeness(
        self,
        completeness: AnalysisCompleteness,
        *,
        analysis_run_id: str | None = None,
        generation_id: str = "",
        pass_id: str | None = None,
        identity_snapshot: dict[str, Any] | None = None,
    ) -> None:
        """Persist one page's coverage.

        With ``analysis_run_id`` and ``pass_id`` the row is appended to the
        pass-scoped history and also updates the run-scoped latest-row pointer.
        A later pass over the same page can therefore never overwrite the
        earlier pass's coverage. ``identity_snapshot`` preserves the identity
        and provenance *as interpreted by this pass*; ``None`` leaves any
        existing snapshot untouched, while an empty dict explicitly clears it
        (for example when a page fails after interpretation).
        """

        now = utcnow()
        identity_json = (
            _canonical_json(identity_snapshot)
            if identity_snapshot is not None
            else None
        )
        common = (
            completeness.page_uid,
            completeness.source_file_sha256,
            1 if completeness.native_complete else 0,
            1 if completeness.ocr_required else 0,
            1 if completeness.ocr_complete else 0,
            completeness.regions_total,
            completeness.regions_completed,
            completeness.regions_unread,
            completeness.regions_inspected_no_text,
            completeness.regions_no_text,
            completeness.page_status,
            completeness.identity_status,
            completeness.identity_applicability,
            completeness.engineering_analysis_status,
            _canonical_json(list(completeness.reasons)),
            now,
        )
        if analysis_run_id is not None and pass_id:
            with self.db.transaction() as cur:
                cur.execute(
                    "INSERT INTO analysis_run_pass_completeness("
                    "analysis_run_id, pass_id, page_uid, source_file_sha256, "
                    "generation_id, native_complete, ocr_required, ocr_complete, "
                    "regions_total, regions_completed, regions_unread, "
                    "regions_inspected_no_text, regions_no_text, page_status, "
                    "identity_status, identity_applicability, "
                    "engineering_analysis_status, reasons_json, "
                    "identity_snapshot_json, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(analysis_run_id, pass_id, page_uid) DO UPDATE SET "
                    "source_file_sha256=excluded.source_file_sha256, "
                    "generation_id=excluded.generation_id, "
                    "native_complete=excluded.native_complete, "
                    "ocr_required=excluded.ocr_required, "
                    "ocr_complete=excluded.ocr_complete, "
                    "regions_total=excluded.regions_total, "
                    "regions_completed=excluded.regions_completed, "
                    "regions_unread=excluded.regions_unread, "
                    "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                    "regions_no_text=excluded.regions_no_text, "
                    "page_status=excluded.page_status, "
                    "identity_status=excluded.identity_status, "
                    "identity_applicability=excluded.identity_applicability, "
                    "engineering_analysis_status=excluded.engineering_analysis_status, "
                    "reasons_json=excluded.reasons_json, "
                    "identity_snapshot_json=COALESCE("
                    "excluded.identity_snapshot_json, identity_snapshot_json), "
                    "updated_at=excluded.updated_at",
                    (
                        str(analysis_run_id),
                        str(pass_id),
                        common[0],
                        common[1],
                        str(generation_id),
                        *common[2:15],
                        identity_json,
                        common[15],
                    ),
                )
                cur.execute(
                    "INSERT INTO analysis_run_completeness("
                    "analysis_run_id, page_uid, source_file_sha256, generation_id, "
                    "pass_id, native_complete, ocr_required, ocr_complete, "
                    "regions_total, regions_completed, regions_unread, "
                    "regions_inspected_no_text, regions_no_text, page_status, "
                    "identity_status, identity_applicability, "
                    "engineering_analysis_status, reasons_json, "
                    "identity_snapshot_json, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(analysis_run_id, page_uid) DO UPDATE SET "
                    "source_file_sha256=excluded.source_file_sha256, "
                    "generation_id=excluded.generation_id, pass_id=excluded.pass_id, "
                    "native_complete=excluded.native_complete, "
                    "ocr_required=excluded.ocr_required, "
                    "ocr_complete=excluded.ocr_complete, "
                    "regions_total=excluded.regions_total, "
                    "regions_completed=excluded.regions_completed, "
                    "regions_unread=excluded.regions_unread, "
                    "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                    "regions_no_text=excluded.regions_no_text, "
                    "page_status=excluded.page_status, "
                    "identity_status=excluded.identity_status, "
                    "identity_applicability=excluded.identity_applicability, "
                    "engineering_analysis_status=excluded.engineering_analysis_status, "
                    "reasons_json=excluded.reasons_json, "
                    "identity_snapshot_json=COALESCE("
                    "excluded.identity_snapshot_json, identity_snapshot_json), "
                    "updated_at=excluded.updated_at",
                    (
                        str(analysis_run_id),
                        common[0],
                        common[1],
                        str(generation_id),
                        str(pass_id),
                        *common[2:15],
                        identity_json,
                        common[15],
                    ),
                )
            return
        if analysis_run_id is not None:
            with self.db.transaction() as cur:
                cur.execute(
                    "INSERT INTO analysis_run_completeness("
                    "analysis_run_id, page_uid, source_file_sha256, generation_id, "
                    "native_complete, ocr_required, ocr_complete, regions_total, "
                    "regions_completed, regions_unread, regions_inspected_no_text, "
                    "regions_no_text, page_status, identity_status, "
                    "identity_applicability, engineering_analysis_status, "
                    "reasons_json, identity_snapshot_json, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(analysis_run_id, page_uid) DO UPDATE SET "
                    "source_file_sha256=excluded.source_file_sha256, "
                    "generation_id=excluded.generation_id, "
                    "native_complete=excluded.native_complete, "
                    "ocr_required=excluded.ocr_required, "
                    "ocr_complete=excluded.ocr_complete, "
                    "regions_total=excluded.regions_total, "
                    "regions_completed=excluded.regions_completed, "
                    "regions_unread=excluded.regions_unread, "
                    "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                    "regions_no_text=excluded.regions_no_text, "
                    "page_status=excluded.page_status, "
                    "identity_status=excluded.identity_status, "
                    "identity_applicability=excluded.identity_applicability, "
                    "engineering_analysis_status=excluded.engineering_analysis_status, "
                    "reasons_json=excluded.reasons_json, "
                    "identity_snapshot_json=COALESCE("
                    "excluded.identity_snapshot_json, identity_snapshot_json), "
                    "updated_at=excluded.updated_at",
                    (
                        str(analysis_run_id),
                        common[0],
                        common[1],
                        str(generation_id),
                        *common[2:15],
                        identity_json,
                        common[15],
                    ),
                )
            return
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO analysis_completeness(page_uid, source_file_sha256, "
                "native_complete, ocr_required, ocr_complete, regions_total, "
                "regions_completed, regions_unread, regions_inspected_no_text, "
                "regions_no_text, page_status, identity_status, "
                "identity_applicability, engineering_analysis_status, "
                "reasons_json, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(page_uid) DO UPDATE SET "
                "source_file_sha256=excluded.source_file_sha256, "
                "native_complete=excluded.native_complete, "
                "ocr_required=excluded.ocr_required, "
                "ocr_complete=excluded.ocr_complete, "
                "regions_total=excluded.regions_total, "
                "regions_completed=excluded.regions_completed, "
                "regions_unread=excluded.regions_unread, "
                "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                "regions_no_text=excluded.regions_no_text, "
                "page_status=excluded.page_status, "
                "identity_status=excluded.identity_status, "
                "identity_applicability=excluded.identity_applicability, "
                "engineering_analysis_status=excluded.engineering_analysis_status, "
                "reasons_json=excluded.reasons_json, updated_at=excluded.updated_at",
                common,
            )

    def get_completeness(
        self,
        page_uid: str,
        *,
        analysis_run_id: str | None = None,
        pass_id: str | None = None,
    ) -> AnalysisCompleteness | None:
        if analysis_run_id is not None and pass_id is not None:
            row = self.db.conn.execute(
                "SELECT * FROM analysis_run_pass_completeness "
                "WHERE analysis_run_id = ? AND pass_id = ? AND page_uid = ?",
                (str(analysis_run_id), str(pass_id), page_uid),
            ).fetchone()
        elif analysis_run_id is not None:
            row = self.db.conn.execute(
                "SELECT * FROM analysis_run_completeness "
                "WHERE analysis_run_id = ? AND page_uid = ?",
                (str(analysis_run_id), page_uid),
            ).fetchone()
        else:
            row = self.db.conn.execute(
                "SELECT * FROM analysis_completeness WHERE page_uid = ?", (page_uid,)
            ).fetchone()
        if row is None:
            return None
        return AnalysisCompleteness(
            page_uid=str(row["page_uid"]),
            source_file_sha256=str(row["source_file_sha256"]),
            native_complete=bool(row["native_complete"]),
            ocr_required=bool(row["ocr_required"]),
            ocr_complete=bool(row["ocr_complete"]),
            regions_total=int(row["regions_total"]),
            regions_completed=int(row["regions_completed"]),
            regions_unread=int(row["regions_unread"]),
            page_status=str(row["page_status"]),
            engineering_analysis_status=str(row["engineering_analysis_status"]),
            reasons=tuple(str(r) for r in json.loads(row["reasons_json"] or "[]")),
            identity_status=str(row["identity_status"] or IDENTITY_NOT_EVALUATED),
            identity_applicability=str(
                row["identity_applicability"]
                if "identity_applicability" in row.keys() and row["identity_applicability"]
                else APPLICABILITY_NOT_EVALUATED
            ),
            regions_inspected_no_text=int(
                row["regions_inspected_no_text"]
                if "regions_inspected_no_text" in row.keys()
                else 0
            ),
            regions_no_text=int(
                row["regions_no_text"] if "regions_no_text" in row.keys() else 0
            ),
        )

    def recompute_completeness(
        self,
        *,
        page_uid: str,
        source_file_sha256: str,
        native_complete: bool,
        ocr_required: bool,
        engineering_analysis_status: str = ENGINEERING_NOT_EVALUATED,
        extra_reasons: Sequence[str] = (),
        analysis_run_id: str | None = None,
        generation_id: str | None = None,
        identity_required: bool = False,
        identity_status: str = IDENTITY_NOT_EVALUATED,
        identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
        pass_id: str | None = None,
        exclude_roles: Sequence[str] = (),
        identity_snapshot: dict[str, Any] | None = None,
    ) -> AnalysisCompleteness:
        clauses = ["r.page_uid = ?"]
        args: list[Any] = [page_uid]
        if generation_id is not None:
            clauses.append("r.generation_id = ?")
            args.append(str(generation_id))
        rows = self.db.conn.execute(
            "SELECT r.region_id, r.role, r.status, r.error, "
            "r.inspection_status, "
            "(SELECT COUNT(*) FROM ocr_lines l WHERE l.region_id = r.region_id) AS line_count "
            "FROM ocr_regions r WHERE " + " AND ".join(clauses),
            tuple(args),
        ).fetchall()
        excluded = {str(role) for role in exclude_roles}
        statuses = tuple(
            RegionReadStatus(
                region_id=str(row["region_id"]),
                role=str(row["role"]),
                status=str(row["status"]),
                required=str(row["role"]) not in excluded,
                line_count=int(row["line_count"]),
                error=row["error"],
                inspection_status=str(
                    row["inspection_status"]
                    if "inspection_status" in row.keys() and row["inspection_status"]
                    else "not_inspected"
                ),
            )
            for row in rows
        )
        extra = list(extra_reasons)
        if excluded:
            extra.append(
                "identity-specific region(s) were not required for this "
                "non-drawing page"
            )
        completeness = compute_completeness(
            page_uid=page_uid,
            source_file_sha256=source_file_sha256,
            native_complete=native_complete,
            ocr_required=ocr_required,
            regions=statuses,
            engineering_analysis_status=engineering_analysis_status,
            extra_reasons=tuple(extra),
            identity_required=identity_required,
            identity_status=identity_status,
            identity_applicability=identity_applicability,
        )
        self.record_completeness(
            completeness,
            analysis_run_id=analysis_run_id,
            generation_id=generation_id or "",
            pass_id=pass_id,
            identity_snapshot=identity_snapshot,
        )
        return completeness

    def record_interpretation(
        self,
        *,
        analysis_run_id: str,
        page_uid: str,
        identity_status: str,
        identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
        pass_id: str | None = None,
        identity_snapshot: dict[str, Any] | None = None,
    ) -> AnalysisCompleteness | None:
        """Attach the interpretation/identity result to a run-scoped page.

        The read-coverage row is never silently promoted: a page whose OCR text
        was read but whose drawing identity is neither resolved nor explicitly
        ambiguous is downgraded to partial. An explicit ambiguity keeps the read
        status truthful while remaining visible in ``identity_status``. A page
        explicitly classified as non-drawing is not downgraded for lacking a
        drawing identity.
        """

        current = self.get_completeness(
            page_uid, analysis_run_id=analysis_run_id, pass_id=pass_id
        )
        if current is None:
            return None
        if identity_status not in (
            IDENTITY_RESOLVED,
            IDENTITY_AMBIGUOUS,
            IDENTITY_UNRESOLVED,
            IDENTITY_NOT_APPLICABLE,
            IDENTITY_INSUFFICIENT,
        ):
            raise OcrStoreError(f"unknown identity status {identity_status!r}")

        page_status = current.page_status
        reasons = list(current.reasons)
        applicability = (
            current.identity_applicability
            if identity_applicability == APPLICABILITY_NOT_EVALUATED
            else identity_applicability
        )
        if (
            identity_status == IDENTITY_UNRESOLVED
            and applicability != "not_applicable"
        ):
            # Read coverage and identity interpretation are independent of
            # whether OCR was required. A native-complete page with an unresolved
            # applicable identity is partial on both the OCR-enabled and
            # OCR-disabled paths; the earlier ``ocr_required`` guard made the
            # same page report differently depending on the feature flag.
            if page_status == PAGE_FULLY_ANALYZED:
                page_status = PAGE_PARTIALLY_ANALYZED
            reasons.append(
                "the page was read but the drawing identity was not resolved or "
                "explicitly retained as ambiguous"
            )
        elif identity_status == IDENTITY_AMBIGUOUS:
            # An admitted competing title-block observation is not resolved
            # merely because native authority selected one identifier. The read
            # coverage state must agree with the aggregate ambiguity projection.
            if page_status == PAGE_FULLY_ANALYZED:
                page_status = PAGE_PARTIALLY_ANALYZED
            reasons.append(
                "drawing identity remains ambiguous; the retained alternatives "
                "are recorded as candidate evidence"
            )
        elif identity_status == IDENTITY_RESOLVED:
            reasons.append("drawing identity resolved")
        elif identity_status == IDENTITY_NOT_APPLICABLE:
            reasons.append(
                "drawing identity is not applicable to this non-drawing page"
            )
        elif identity_status == IDENTITY_INSUFFICIENT:
            if page_status == PAGE_FULLY_ANALYZED:
                page_status = PAGE_PARTIALLY_ANALYZED
            reasons.append(
                "insufficient evidence to classify the drawing identity as "
                "drawing-like or non-drawing"
            )

        if applicability == "not_applicable" and current.ocr_required:
            # A non-drawing page does not need a title-block read. Recompute read
            # coverage with identity-specific regions marked not required, while
            # still preserving every region row for audit.
            generation_row = self.db.conn.execute(
                "SELECT generation_id FROM analysis_run_completeness "
                "WHERE analysis_run_id = ? AND page_uid = ?",
                (str(analysis_run_id), page_uid),
            ).fetchone()
            generation_id = (
                str(generation_row["generation_id"]) if generation_row else ""
            )
            non_drawing = self.recompute_completeness(
                page_uid=page_uid,
                source_file_sha256=current.source_file_sha256,
                native_complete=current.native_complete,
                ocr_required=current.ocr_required,
                engineering_analysis_status=current.engineering_analysis_status,
                extra_reasons=current.reasons,
                identity_required=False,
                identity_status=IDENTITY_NOT_APPLICABLE,
                identity_applicability="not_applicable",
                analysis_run_id=analysis_run_id,
                generation_id=generation_id,
                pass_id=pass_id,
                exclude_roles=("title_block",),
                identity_snapshot=identity_snapshot,
            )
            return non_drawing

        updated = AnalysisCompleteness(
            page_uid=current.page_uid,
            source_file_sha256=current.source_file_sha256,
            native_complete=current.native_complete,
            ocr_required=current.ocr_required,
            ocr_complete=current.ocr_complete,
            regions_total=current.regions_total,
            regions_completed=current.regions_completed,
            regions_unread=current.regions_unread,
            page_status=page_status,
            engineering_analysis_status=current.engineering_analysis_status,
            reasons=tuple(dict.fromkeys(reasons)),
            identity_status=identity_status,
            identity_applicability=applicability,
            regions_inspected_no_text=current.regions_inspected_no_text,
            regions_no_text=current.regions_no_text,
        )
        row = self.db.conn.execute(
            "SELECT generation_id FROM analysis_run_completeness "
            "WHERE analysis_run_id = ? AND page_uid = ?",
            (str(analysis_run_id), page_uid),
        ).fetchone()
        generation_id = str(row["generation_id"]) if row else ""
        self.record_completeness(
            updated,
            analysis_run_id=analysis_run_id,
            generation_id=generation_id,
            pass_id=pass_id,
            identity_snapshot=identity_snapshot,
        )
        return updated

    # -- restart / recovery ------------------------------------------------
    def recover_interrupted(
        self,
        *,
        analysis_run_id: str | None = None,
        generation_id: str | None = None,
    ) -> dict[str, int]:
        """Reset interrupted work to pending; never mark it completed.

        Completed rows are untouched. Running rows are returned to ``pending``
        so a later attempt can reuse the cache and retry. The interrupted run
        itself is recorded as ``interrupted`` with an explicit error.

        When ``analysis_run_id`` is supplied, only that analysis run's OCR work
        is recovered. A concurrent indexing process on another run in the same
        database is never disturbed. ``generation_id`` further narrows recovery
        to the active plan generation.
        """

        region_clauses = ["status = ?"]
        region_args: list[Any] = [REGION_RUNNING]
        run_clauses = ["status = ?"]
        run_args: list[Any] = [OCR_RUN_RUNNING]
        if analysis_run_id is not None:
            region_clauses.append(
                "run_id IN (SELECT run_id FROM ocr_runs WHERE analysis_run_id = ?)"
            )
            region_args.append(str(analysis_run_id))
            run_clauses.append("analysis_run_id = ?")
            run_args.append(str(analysis_run_id))
        if generation_id is not None:
            region_clauses.append("generation_id = ?")
            region_args.append(str(generation_id))
            run_clauses.append(
                "run_id IN (SELECT run_id FROM ocr_regions WHERE generation_id = ?)"
            )
            run_args.append(str(generation_id))

        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE ocr_regions SET status = ?, error = ?, completed_at = NULL "
                "WHERE " + " AND ".join(region_clauses),
                (REGION_PENDING, "interrupted before completion", *region_args),
            )
            regions = int(cur.rowcount or 0)
            cur.execute(
                "UPDATE ocr_runs SET status = ?, completed_at = ?, "
                "error = COALESCE(error, 'interrupted before completion') "
                "WHERE " + " AND ".join(run_clauses),
                (OCR_RUN_INTERRUPTED, now, *run_args),
            )
            runs = int(cur.rowcount or 0)
        return {"runs": runs, "regions": regions}

    def region_status_counts(
        self, page_uid: str, *, generation_id: str | None = None
    ) -> dict[str, int]:
        if generation_id is None:
            rows = self.db.conn.execute(
                "SELECT status, COUNT(*) AS n FROM ocr_regions WHERE page_uid = ? "
                "GROUP BY status",
                (page_uid,),
            ).fetchall()
        else:
            rows = self.db.conn.execute(
                "SELECT status, COUNT(*) AS n FROM ocr_regions "
                "WHERE page_uid = ? AND generation_id = ? GROUP BY status",
                (page_uid, str(generation_id)),
            ).fetchall()
        return {str(row["status"]): int(row["n"]) for row in rows}
