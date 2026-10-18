"""Processing controller: coordinates discovery, extraction, persistence,
recovery and run bookkeeping.

The controller is deliberately independent of any AI/chat session. Every piece
of state it needs lives in SQLite, so a run can be interrupted and resumed by a
fresh process.
"""

from __future__ import annotations

import time
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import discovery as disc
from .config import Config
from .constants import (
    FILE_CHANGED,
    FILE_EXTRACTED,
    FILE_FAILED,
    FILE_PENDING,
    FILE_PROCESSING,
    FILE_UNREADABLE,
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
    RUN_COMPLETED,
    RUN_CREATED,
    RUN_DISCOVERED,
    RUN_FAILED,
    RUN_RUNNING,
    STAGE_DISCOVERY,
    STAGE_OPEN,
    STAGE_PAGE,
)
from .extraction import PdfOpenError, extract_page, open_document, read_document_info
from .identity import manifest_fingerprint, page_uid
from .storage import Database, utcnow

TERMINAL_PAGE_STATES = (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED, PAGE_FAILED)


class RunNotFoundError(Exception):
    pass


class ManifestChangedError(Exception):
    """Raised when a resume scan no longer matches the run's manifest.

    The engine refuses to fold changed input into an existing run, because that
    would silently replace the provenance of a completed analysis.
    """

    def __init__(self, run_id: str, diff: disc.ManifestDiff):
        self.run_id = run_id
        self.diff = diff
        super().__init__(
            f"Source manifest for run {run_id} has changed ({diff.describe()}). "
            "Start a new run instead of resuming."
        )


@dataclass
class ProcessOutcome:
    run_id: str
    status: str
    discovered_files: int = 0
    total_pages: int = 0
    extracted_now: int = 0
    reused_pages: int = 0
    failed_pages: int = 0
    alternative_pages: int = 0
    incomplete_pages: int = 0
    errors: int = 0
    duration_s: float = 0.0
    complete: bool = False
    counts: dict[str, int] = field(default_factory=dict)


def _new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"run-{stamp}-{uuid.uuid4().hex[:8]}"


class ProcessingController:
    def __init__(self, db: Database, config: Config):
        self.db = db
        self.config = config

    # ------------------------------------------------------------------
    # Run creation + discovery
    # ------------------------------------------------------------------
    def create_run(self, source_root: str | Path, notes: str | None = None) -> str:
        root = Path(source_root).resolve()
        run_id = _new_run_id()
        self.db.create_run(
            run_id=run_id,
            source_root=str(root),
            engine_version=self.config.engine_version,
            min_native_text_chars=self.config.min_native_text_chars,
            notes=notes,
        )
        self.db.add_event(run_id, "created", f"source_root={root}")
        self._discover(run_id, root)
        return run_id

    def _discover(self, run_id: str, root: Path) -> disc.DiscoveryResult:
        result = disc.discover(root, hash_files=True)
        self.db.add_event(
            run_id,
            "discovery",
            f"pdfs={result.pdf_count} readable={result.readable_count} errors={result.error_count}",
        )

        for entry in result.files:
            if not entry.readable:
                run_file_id = self.db.add_run_file(
                    run_id=run_id,
                    rel_path=entry.rel_path,
                    sha256=None,
                    size_bytes=entry.size_bytes,
                    mtime=entry.mtime,
                    page_count=None,
                    status=FILE_UNREADABLE,
                    first_error=entry.error,
                )
                self.db.add_error(
                    run_id,
                    STAGE_DISCOVERY,
                    "unreadable_source",
                    entry.error or "unreadable source file",
                    run_file_id=run_file_id,
                )
                continue

            info = read_document_info(entry.abs_path)
            if info.valid:
                self._register_valid_file(run_id, entry, info)
            else:
                self._register_invalid_file(run_id, entry, info)

        # Persist the immutable manifest fingerprint for this run.
        manifest = self.db.manifest(run_id)
        fingerprint = manifest_fingerprint(manifest)
        file_counts = self.db.count_run_files_by_status(run_id)
        total_pages = self.db.total_pages_for_run(run_id)
        self.db.update_run(
            run_id,
            source_root_hash=fingerprint,
            status=RUN_DISCOVERED,
            total_files=sum(file_counts.values()),
            total_pages=total_pages,
        )
        return result

    def _register_valid_file(self, run_id: str, entry: disc.DiscoveredFile, info) -> None:
        self.db.upsert_source_file(
            sha256=entry.sha256,
            size_bytes=entry.size_bytes or 0,
            info=info,
            validation_status="valid",
        )
        run_file_id = self.db.add_run_file(
            run_id=run_id,
            rel_path=entry.rel_path,
            sha256=entry.sha256,
            size_bytes=entry.size_bytes,
            mtime=entry.mtime,
            page_count=info.page_count,
            status=FILE_PENDING,
        )
        for index in range(info.page_count or 0):
            puid = page_uid(entry.sha256, index)
            self.db.ensure_page(puid, entry.sha256, index)
            existing = self.db.page_status(puid)
            if existing in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED):
                self.db.add_run_page(
                    run_id, run_file_id, puid, index, status=existing, reused=True
                )
            else:
                self.db.add_run_page(
                    run_id, run_file_id, puid, index, status=PAGE_PENDING, reused=False
                )

    def _register_invalid_file(self, run_id: str, entry: disc.DiscoveredFile, info) -> None:
        self.db.upsert_source_file(
            sha256=entry.sha256,
            size_bytes=entry.size_bytes or 0,
            info=info,
            validation_status=info.error_type or "invalid",
            validation_error=info.error,
        )
        run_file_id = self.db.add_run_file(
            run_id=run_id,
            rel_path=entry.rel_path,
            sha256=entry.sha256,
            size_bytes=entry.size_bytes,
            mtime=entry.mtime,
            page_count=info.page_count,
            status=FILE_FAILED,
            first_error=info.error,
        )
        self.db.add_error(
            run_id,
            STAGE_OPEN,
            info.error_type or "invalid_pdf",
            info.error or "invalid PDF",
            run_file_id=run_file_id,
        )
        # If the page count is known, account for each page explicitly so no
        # source page is silently omitted.
        for index in range(info.page_count or 0):
            puid = page_uid(entry.sha256, index)
            self.db.ensure_page(puid, entry.sha256, index)
            self.db.mark_page_failed(puid)
            self.db.add_run_page(
                run_id, run_file_id, puid, index, status=PAGE_FAILED, reused=False
            )

    # ------------------------------------------------------------------
    # Processing
    # ------------------------------------------------------------------
    def start_run(
        self, source_root: str | Path, notes: str | None = None, limit: int | None = None
    ) -> ProcessOutcome:
        run_id = self.create_run(source_root, notes=notes)
        return self.process(run_id, limit=limit)

    def resume(self, run_id: str, limit: int | None = None) -> ProcessOutcome:
        run = self.db.get_run(run_id)
        if run is None:
            raise RunNotFoundError(run_id)
        root = Path(run["source_root"])
        result = disc.discover(root, hash_files=True)
        diff = disc.diff_manifest(self.db.manifest(run_id), disc.manifest_map(result.files))
        if not diff.identical:
            self.db.add_event(run_id, "manifest_changed", diff.describe())
            raise ManifestChangedError(run_id, diff)
        self.db.add_event(run_id, "resume", "manifest verified")
        return self.process(run_id, limit=limit)

    def process(self, run_id: str, limit: int | None = None) -> ProcessOutcome:
        run = self.db.get_run(run_id)
        if run is None:
            raise RunNotFoundError(run_id)
        root = Path(run["source_root"])
        min_chars = int(run["min_native_text_chars"])
        started = time.perf_counter()

        # Recovery: any page left "processing" by a dead process is retried.
        reverted = self.db.reset_processing_run_pages(run_id)
        if reverted:
            self.db.add_event(run_id, "recovery", f"reverted {reverted} in-flight page(s)")

        if run["started_at"] is None:
            self.db.update_run(run_id, started_at=utcnow(), status=RUN_RUNNING)
        else:
            self.db.update_run(run_id, status=RUN_RUNNING)

        extracted_now = 0
        pending_total = len(self.db.run_page_ids_for_status(run_id, PAGE_PENDING))

        for run_file in self.db.get_run_files(run_id):
            if limit is not None and extracted_now >= limit:
                break
            if run_file["status"] in (FILE_FAILED, FILE_UNREADABLE, FILE_CHANGED):
                continue
            pending_pages = [
                rp
                for rp in self.db.get_run_pages_for_file(run_file["run_file_id"])
                if rp["status"] == PAGE_PENDING
            ]
            if not pending_pages:
                self._refresh_file_status(run_file["run_file_id"])
                continue

            abs_path = root / Path(run_file["rel_path"])
            if not self._verify_unchanged(run_id, run_file, abs_path):
                continue
            if limit is not None:
                remaining = limit - extracted_now
                pending_pages = pending_pages[:remaining]

            self.db.update_run_file_status(run_file["run_file_id"], FILE_PROCESSING)
            extracted_now += self._process_file_pages(
                run_id, run_file, abs_path, pending_pages, min_chars
            )
            self._refresh_file_status(run_file["run_file_id"])

        status = self._finalize_run_status(run_id)
        counts = self.db.count_run_pages_by_status(run_id)
        errors = len(self.db.get_errors(run_id))
        outcome = ProcessOutcome(
            run_id=run_id,
            status=status,
            discovered_files=len(self.db.get_run_files(run_id)),
            total_pages=self.db.total_pages_for_run(run_id),
            extracted_now=extracted_now,
            reused_pages=self.db.count_reused_run_pages(run_id),
            failed_pages=counts.get(PAGE_FAILED, 0),
            alternative_pages=counts.get(PAGE_ALTERNATIVE_REQUIRED, 0),
            incomplete_pages=counts.get(PAGE_PENDING, 0) + counts.get(PAGE_PROCESSING, 0),
            errors=errors,
            duration_s=round(time.perf_counter() - started, 3),
            complete=(status == RUN_COMPLETED),
            counts=counts,
        )
        self.db.add_event(
            run_id,
            "summary",
            f"status={status} pending_before={pending_total} extracted_now={extracted_now} "
            f"extracted={counts.get(PAGE_EXTRACTED, 0)} "
            f"alternative={counts.get(PAGE_ALTERNATIVE_REQUIRED, 0)} "
            f"failed={counts.get(PAGE_FAILED, 0)}",
        )
        return outcome

    def _verify_unchanged(self, run_id: str, run_file, abs_path: Path) -> bool:
        """Re-hash a source file immediately before reading it.

        If the bytes changed since discovery, the file is invalidated rather
        than mixed into a run that recorded a different content hash.
        """
        if not abs_path.exists():
            self._invalidate_file(run_id, run_file, "file disappeared after discovery")
            return False
        try:
            current = disc.sha256_file(abs_path)
        except OSError as exc:
            self._invalidate_file(run_id, run_file, f"re-hash failed: {exc}")
            return False
        if current != run_file["sha256"]:
            self._invalidate_file(
                run_id,
                run_file,
                f"content changed after discovery (was {run_file['sha256'][:12]}..., now {current[:12]}...)",
            )
            return False
        return True

    def _invalidate_file(self, run_id: str, run_file, reason: str) -> None:
        self.db.update_run_file_status(run_file["run_file_id"], FILE_CHANGED, first_error=reason)
        self.db.add_error(
            run_id,
            STAGE_OPEN,
            "source_changed",
            reason,
            run_file_id=run_file["run_file_id"],
        )
        for rp in self.db.get_run_pages_for_file(run_file["run_file_id"]):
            if rp["status"] in (PAGE_PENDING, PAGE_PROCESSING):
                self.db.mark_run_page_failed(rp["run_page_id"])
        self.db.add_event(run_id, "invalidated", f"{run_file['rel_path']}: {reason}")

    def _process_file_pages(
        self,
        run_id: str,
        run_file,
        abs_path: Path,
        run_pages: list,
        min_chars: int,
    ) -> int:
        extracted_now = 0
        try:
            doc = open_document(str(abs_path))
        except PdfOpenError as exc:
            reason = f"{exc.__class__.__name__}: {exc}"
            self.db.update_run_file_status(run_file["run_file_id"], FILE_FAILED, reason)
            self.db.add_error(
                run_id, STAGE_OPEN, "open_failed", reason,
                run_file_id=run_file["run_file_id"],
            )
            for rp in self.db.get_run_pages_for_file(run_file["run_file_id"]):
                if rp["status"] in (PAGE_PENDING, PAGE_PROCESSING):
                    self.db.mark_run_page_failed(rp["run_page_id"])
                    self.db.mark_page_failed(rp["page_uid"])
            return 0

        try:
            for rp in run_pages:
                self.db.claim_run_page(rp["run_page_id"])
                self.db.mark_page_processing(rp["page_uid"])
                t0 = time.perf_counter()
                try:
                    page = extract_page(doc, int(rp["page_index"]), min_chars)
                    ms = int((time.perf_counter() - t0) * 1000)
                    geometry = {
                        "width_pt": page.width_pt,
                        "height_pt": page.height_pt,
                        "mediabox": page.mediabox,
                        "cropbox": page.cropbox,
                        "rect": page.rect,
                        "rotation": page.rotation,
                        "char_count": page.char_count,
                        "text_block_count": page.text_block_count,
                        "text_line_count": len(page.lines),
                        "span_count": len(page.spans),
                        "image_block_count": page.image_block_count,
                    }
                    self.db.save_page_extraction(
                        page_uid=rp["page_uid"],
                        geometry=geometry,
                        status=page.status,
                        requires_alternative=page.requires_alternative,
                        warnings=page.warnings,
                        blocks=page.blocks,
                        lines=page.lines,
                        spans=page.spans,
                        extraction_ms=ms,
                        vector_geometry=page.vector_geometry,
                    )
                    self.db.complete_run_page(rp["run_page_id"], page.status, reused=False)
                except Exception as exc:  # per-page failure is recoverable
                    self.db.mark_page_failed(rp["page_uid"])
                    self.db.mark_run_page_failed(rp["run_page_id"])
                    self.db.add_error(
                        run_id,
                        STAGE_PAGE,
                        exc.__class__.__name__,
                        str(exc) or exc.__class__.__name__,
                        run_file_id=run_file["run_file_id"],
                        page_uid=rp["page_uid"],
                        page_index=int(rp["page_index"]),
                        traceback_text=traceback.format_exc(limit=5),
                    )
                extracted_now += 1
        finally:
            doc.close()
        return extracted_now

    def _refresh_file_status(self, run_file_id: int) -> None:
        pages = self.db.get_run_pages_for_file(run_file_id)
        if not pages:
            return
        statuses = [p["status"] for p in pages]
        if any(s in (PAGE_PENDING, PAGE_PROCESSING) for s in statuses):
            new_status = FILE_PENDING
        elif any(s == PAGE_FAILED for s in statuses):
            new_status = FILE_FAILED
        else:
            new_status = FILE_EXTRACTED
        self.db.update_run_file_status(run_file_id, new_status)

    def _finalize_run_status(self, run_id: str) -> str:
        run = self.db.get_run(run_id)
        counts = self.db.count_run_pages_by_status(run_id)
        incomplete = counts.get(PAGE_PENDING, 0) + counts.get(PAGE_PROCESSING, 0)
        if incomplete > 0:
            self.db.update_run(run_id, status=RUN_RUNNING)
            return RUN_RUNNING
        file_counts = self.db.count_run_files_by_status(run_id)
        problem = (
            counts.get(PAGE_FAILED, 0) > 0
            or file_counts.get(FILE_FAILED, 0) > 0
            or file_counts.get(FILE_CHANGED, 0) > 0
            or file_counts.get(FILE_UNREADABLE, 0) > 0
        )
        status = RUN_FAILED if problem else RUN_COMPLETED
        if run is not None and run["completed_at"] is None:
            self.db.update_run(run_id, status=status, completed_at=utcnow())
        else:
            self.db.update_run(run_id, status=status)
        return status

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def status(self, run_id: str) -> dict:
        run = self.db.get_run(run_id)
        if run is None:
            raise RunNotFoundError(run_id)
        page_counts = self.db.count_run_pages_by_status(run_id)
        file_counts = self.db.count_run_files_by_status(run_id)
        return {
            "run_id": run["run_id"],
            "status": run["status"],
            "created_at": run["created_at"],
            "started_at": run["started_at"],
            "completed_at": run["completed_at"],
            "source_root": run["source_root"],
            "source_root_hash": run["source_root_hash"],
            "engine_version": run["engine_version"],
            "schema_version": run["schema_version"],
            "total_files": run["total_files"],
            "total_pages": run["total_pages"],
            "page_states": page_counts,
            "file_states": file_counts,
            "spans": self.db.count_run_spans(run_id),
            "reused_pages": self.db.count_reused_run_pages(run_id),
            "errors": len(self.db.get_errors(run_id)),
        }
