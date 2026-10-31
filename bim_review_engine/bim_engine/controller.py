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
    INDEX_PENDING,
    RUN_COMPLETED,
    RUN_CREATED,
    RUN_DISCOVERED,
    RUN_FAILED,
    RUN_RUNNING,
    STAGE_DISCOVERY,
    STAGE_OPEN,
    STAGE_PAGE,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
)
from .extraction import PdfOpenError, extract_page, open_document, read_document_info
from .identity import manifest_fingerprint, page_uid
from .input_accountability import (
    DISPOSITION_FAILED,
    DISPOSITION_PENDING,
    INPUT_KIND_PDF,
    INPUT_KIND_UNSUPPORTED,
    INPUT_STATUS_ACCEPTED,
    INPUT_STATUS_CHANGED,
    INPUT_STATUS_DEFERRED,
    INPUT_STATUS_DISAPPEARED,
    INPUT_STATUS_ENCRYPTED,
    INPUT_STATUS_FAILED,
    INPUT_STATUS_INVALID,
    INPUT_STATUS_PENDING,
    INPUT_STATUS_PROCESSED,
    INPUT_STATUS_PROCESSED_WITH_LIMITS,
    INPUT_STATUS_PROCESSING,
    INPUT_STATUS_UNREADABLE,
    INPUT_STATUS_UNSUPPORTED,
    INPUT_STATUS_ZERO_PAGES,
    disposition_for_status,
    input_occurrence_id,
    is_terminal_input_status,
)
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


@dataclass(frozen=True)
class ManifestState:
    """Read-only reconciliation of a run's registered source manifest.

    This is the deliberate decision point between *resuming* a run and starting
    a *fresh* run. It never writes; the caller (the desktop shell) may only
    create a new run after a genuine content change, and a resume still performs
    its own fail-closed manifest verification.
    """

    run_id: str
    source_root: str
    source_root_available: bool
    status: str
    current: bool
    refresh_required: bool
    can_start_fresh: bool
    checked_files: int
    added_files: tuple[str, ...] = ()
    changed_files: tuple[str, ...] = ()
    removed_files: tuple[str, ...] = ()
    unreadable_files: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "source_root": self.source_root,
            "source_root_available": self.source_root_available,
            "status": self.status,
            "current": self.current,
            "refresh_required": self.refresh_required,
            "can_start_fresh": self.can_start_fresh,
            "checked_files": self.checked_files,
            "added_files": list(self.added_files),
            "changed_files": list(self.changed_files),
            "removed_files": list(self.removed_files),
            "unreadable_files": list(self.unreadable_files),
        }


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

    def manifest_state(self, run_id: str) -> ManifestState:
        """Re-hash the current source and classify it for resume vs fresh run.

        * ``current`` - the registered bytes are verified unchanged.
        * ``changed`` - readable content changed or new PDFs appeared. A caller
          may deliberately start a fresh run; the old run and its evidence are
          never reinterpreted in place.
        * ``missing`` - a registered source disappeared.
        * ``unreadable`` - a registered/added source cannot be hashed now.
        * ``unavailable`` - the source root itself cannot be opened.

        The read is purely local and never mutates the database.
        """
        run = self.db.get_run(run_id)
        if run is None:
            raise RunNotFoundError(run_id)
        root_text = str(run["source_root"] or "")
        root = Path(root_text) if root_text else None
        root_available = bool(root is not None and root.is_dir())
        if not root_available:
            return ManifestState(
                run_id=run_id,
                source_root=root_text,
                source_root_available=False,
                status="unavailable",
                current=False,
                refresh_required=False,
                can_start_fresh=False,
                checked_files=len(self.db.get_run_files(run_id)),
            )
        result = disc.discover(root, hash_files=True)
        stored = self.db.manifest(run_id)
        diff = disc.diff_manifest(stored, disc.manifest_map(result.files))
        current = {entry.rel_path: entry for entry in result.files}
        readable_changed = sorted(
            rel
            for rel in diff.changed
            if current.get(rel) is not None
            and current[rel].readable
            and current[rel].sha256 is not None
        )
        unreadable = sorted(
            entry.rel_path for entry in result.files if not entry.readable
        )
        if diff.removed:
            status = "missing"
            can_start_fresh = False
            refresh_required = False
        elif unreadable or (diff.changed and not readable_changed):
            status = "unreadable"
            can_start_fresh = False
            refresh_required = False
        elif diff.added or readable_changed:
            status = "changed"
            can_start_fresh = True
            refresh_required = True
        else:
            status = "current"
            can_start_fresh = True
            refresh_required = False
        return ManifestState(
            run_id=run_id,
            source_root=str(root),
            source_root_available=True,
            status=status,
            current=status == "current",
            refresh_required=refresh_required,
            can_start_fresh=can_start_fresh,
            checked_files=len(result.files),
            added_files=tuple(diff.added),
            changed_files=tuple(diff.changed),
            removed_files=tuple(diff.removed),
            unreadable_files=tuple(unreadable),
        )

    def _discover(self, run_id: str, root: Path) -> disc.DiscoveryResult:
        result = disc.discover(root, hash_files=True)
        self.db.add_event(
            run_id,
            "discovery",
            f"pdfs={result.pdf_count} readable={result.readable_count} "
            f"errors={result.error_count} unsupported={len(result.unsupported)}",
        )

        content_first: dict[str, str] = {}
        ordinal = 0
        for entry in result.files:
            input_id = input_occurrence_id(run_id, entry.rel_path, INPUT_KIND_PDF)
            duplicate_of = None
            if entry.sha256:
                duplicate_of = content_first.get(entry.sha256)
                if duplicate_of is None:
                    content_first[entry.sha256] = input_id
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
                self._add_input(
                    run_id, input_id, ordinal, entry, INPUT_KIND_PDF,
                    status=INPUT_STATUS_UNREADABLE,
                    reason=entry.error or "unreadable source file",
                    run_file_id=run_file_id,
                    duplicate_of=duplicate_of,
                )
                ordinal += 1
                continue

            info = read_document_info(entry.abs_path)
            if info.valid and int(info.page_count or 0) > 0:
                self._register_valid_file(
                    run_id, entry, info, input_id, ordinal, duplicate_of
                )
            elif info.valid:
                self._register_zero_page_file(
                    run_id, entry, info, input_id, ordinal, duplicate_of
                )
            else:
                self._register_invalid_file(
                    run_id, entry, info, input_id, ordinal, duplicate_of
                )
            ordinal += 1

        for entry in result.unsupported:
            input_id = input_occurrence_id(
                run_id, entry.rel_path, INPUT_KIND_UNSUPPORTED
            )
            self._add_input(
                run_id, input_id, ordinal, entry, INPUT_KIND_UNSUPPORTED,
                status=INPUT_STATUS_UNSUPPORTED,
                reason="unsupported file type (not a PDF drawing)",
                page_count=0,
            )
            ordinal += 1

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

    # -- input occurrence registration ------------------------------------
    def _add_input(
        self,
        run_id: str,
        input_id: str,
        ordinal: int,
        entry: disc.DiscoveredFile,
        kind: str,
        *,
        status: str,
        reason: str | None = None,
        run_file_id: int | None = None,
        page_count: int = 0,
        pages_discovered: int | None = None,
        duplicate_of: str | None = None,
    ) -> None:
        self.db.add_run_input(
            input_id=input_id,
            run_id=run_id,
            ordinal=ordinal,
            rel_path=entry.rel_path,
            abs_path=entry.abs_path,
            kind=kind,
            status=status,
            disposition=disposition_for_status(status),
            reason=reason,
            content_duplicate_of_input_id=duplicate_of,
            run_file_id=run_file_id,
            page_count=page_count,
            pages_discovered=(
                int(pages_discovered)
                if pages_discovered is not None
                else int(page_count or 0)
            ),
            sha256=entry.sha256,
            size_bytes=entry.size_bytes,
            mtime=entry.mtime,
        )

    def _register_valid_file(
        self,
        run_id: str,
        entry: disc.DiscoveredFile,
        info,
        input_id: str,
        ordinal: int,
        duplicate_of: str | None = None,
    ) -> None:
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
        self._add_input(
            run_id, input_id, ordinal, entry, INPUT_KIND_PDF,
            status=INPUT_STATUS_ACCEPTED,
            run_file_id=run_file_id,
            page_count=int(info.page_count or 0),
            duplicate_of=duplicate_of,
        )
        for index in range(info.page_count or 0):
            puid = page_uid(entry.sha256, index)
            self.db.ensure_page(puid, entry.sha256, index)
            existing_page = self.db.get_run_page_by_uid(run_id, puid)
            existing_global = self.db.page_status(puid)
            page_row = self.db.get_page(puid)
            try:
                stored_rotation = int(page_row["rotation"] or 0) if page_row else 0
            except (KeyError, IndexError, TypeError, ValueError):
                stored_rotation = 0
            # A page extracted under an older geometry extractor must not be
            # presented as current merely because the PDF bytes are unchanged.
            # The extractor version is part of the evidence, not only the source
            # hash. A stale version is re-queued here and re-extracted by the
            # normal pending-page path.
            #
            # A missing geometry row is current only for an unrotated page (for
            # example a scanned page with no vector work). Extractor 2.1.0 wrote
            # no geometry at all for a rotated page, so that legacy state must be
            # re-queued even though the source bytes are unchanged. A rotated
            # page that genuinely has no vector work keeps current state through
            # the empty geometry row written by the current extractor.
            geometry_version = self.db.get_page_geometry_version(puid)
            geometry_current = existing_global in (
                PAGE_EXTRACTED,
                PAGE_ALTERNATIVE_REQUIRED,
            ) and (
                str(geometry_version) == TAGGED_DIMENSION_EXTRACTOR_VERSION
                or (geometry_version is None and stored_rotation == 0)
            )
            if geometry_current:
                run_page_id = self.db.add_run_page(
                    run_id, run_file_id, puid, index, status=existing_global, reused=True
                )
                if existing_page is not None:
                    # The shared run/page row may still be pending from an
                    # earlier stale discovery. Current geometry proves the
                    # extracted evidence exists again, so the reused status is
                    # authoritative for this occurrence.
                    with self.db.transaction() as cur:
                        cur.execute(
                            "UPDATE run_pages SET status = ?, reused = 1 "
                            "WHERE run_page_id = ?",
                            (existing_global, run_page_id),
                        )
            else:
                run_page_id = self.db.add_run_page(
                    run_id, run_file_id, puid, index, status=PAGE_PENDING, reused=False
                )
                if existing_page is not None:
                    # ``add_run_page`` ignores a duplicate run/page row and
                    # returns the existing row, whose status may still be
                    # ``extracted``. Re-queue that shared row explicitly so a
                    # same-run recovery with stale geometry really re-extracts.
                    with self.db.transaction() as cur:
                        cur.execute(
                            "UPDATE run_pages SET status = ?, reused = 0 "
                            "WHERE run_page_id = ?",
                            (PAGE_PENDING, run_page_id),
                        )
            # ``reused`` describes a shared *occurrence* (a duplicate-content
            # input or current geometry). A same-run recovery whose persisted
            # geometry is stale is scheduled for re-extraction and is not
            # counted as reused evidence. ``stale_geometry`` keeps the reason
            # distinct from a genuine current-evidence reuse.
            reused = geometry_current or (
                existing_page is not None and duplicate_of is not None
            )
            stale_geometry = (
                existing_global in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)
                and not geometry_current
            )
            status = existing_global if geometry_current else PAGE_PENDING
            self.db.add_run_input_page(
                input_id=input_id,
                run_id=run_id,
                run_page_id=run_page_id,
                page_uid=puid,
                page_index=index,
                disposition=self._input_page_disposition(status, reused),
                reused=reused,
                reason=(
                    "shared page occurrence; geometry scheduled for re-extraction"
                    if stale_geometry and reused
                    else "shared identical-content evidence"
                    if (duplicate_of or reused)
                    else None
                ),
            )
        self._refresh_input_status(input_id)

    def _register_zero_page_file(
        self,
        run_id: str,
        entry: disc.DiscoveredFile,
        info,
        input_id: str,
        ordinal: int,
        duplicate_of: str | None = None,
    ) -> None:
        reason = "PDF is structurally usable but contains zero pages"
        self.db.upsert_source_file(
            sha256=entry.sha256,
            size_bytes=entry.size_bytes or 0,
            info=info,
            validation_status="zero_pages",
            validation_error=reason,
        )
        run_file_id = self.db.add_run_file(
            run_id=run_id,
            rel_path=entry.rel_path,
            sha256=entry.sha256,
            size_bytes=entry.size_bytes,
            mtime=entry.mtime,
            page_count=0,
            status=FILE_FAILED,
            first_error=reason,
        )
        self.db.add_error(
            run_id, STAGE_OPEN, "zero_pages", reason, run_file_id=run_file_id
        )
        self._add_input(
            run_id, input_id, ordinal, entry, INPUT_KIND_PDF,
            status=INPUT_STATUS_ZERO_PAGES,
            reason=reason,
            run_file_id=run_file_id,
            page_count=0,
            duplicate_of=duplicate_of,
        )

    def _register_invalid_file(
        self,
        run_id: str,
        entry: disc.DiscoveredFile,
        info,
        input_id: str,
        ordinal: int,
        duplicate_of: str | None = None,
    ) -> None:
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
        error_text = str(info.error or "").lower()
        encrypted = bool(info.needs_pass) or "password" in error_text or "encrypt" in error_text
        input_status = INPUT_STATUS_ENCRYPTED if encrypted else INPUT_STATUS_INVALID
        self._add_input(
            run_id, input_id, ordinal, entry, INPUT_KIND_PDF,
            status=input_status,
            reason=info.error or "invalid PDF",
            run_file_id=run_file_id,
            page_count=int(info.page_count or 0),
            duplicate_of=duplicate_of,
        )
        # If the page count is known, account for each page explicitly so no
        # source page is silently omitted.
        for index in range(info.page_count or 0):
            puid = page_uid(entry.sha256, index)
            self.db.ensure_page(puid, entry.sha256, index)
            self.db.mark_page_failed(puid)
            run_page_id = self.db.add_run_page(
                run_id, run_file_id, puid, index, status=PAGE_FAILED, reused=False
            )
            self.db.add_run_input_page(
                input_id=input_id,
                run_id=run_id,
                run_page_id=run_page_id,
                page_uid=puid,
                page_index=index,
                disposition="failed",
                reused=False,
                reason=info.error or "invalid PDF",
            )
        registered = int(info.page_count or 0)
        self.db.update_run_input(
            input_id,
            pages_registered=registered,
            pages_failed=registered,
        )

    @staticmethod
    def _input_page_disposition(status: str, reused: bool) -> str:
        if status in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED):
            return "shared_evidence" if reused else "processed"
        if status == PAGE_FAILED:
            return "failed"
        if status in (PAGE_PENDING, PAGE_PROCESSING):
            return "pending"
        return str(status or "pending")

    def _refresh_input_status(self, input_id: str) -> None:
        """Recompute one occurrence disposition from its shared page rows.

        This is the authoritative occurrence-level projection. It never marks a
        failed/unsupported/invalid input as processed and never hides a pending
        shared page behind another occurrence's completed evidence.
        """

        row = self.db.get_run_input(input_id)
        if row is None:
            return
        if str(row["status"]) in {
            INPUT_STATUS_UNSUPPORTED,
            INPUT_STATUS_INVALID,
            INPUT_STATUS_UNREADABLE,
            INPUT_STATUS_ENCRYPTED,
            INPUT_STATUS_ZERO_PAGES,
            INPUT_STATUS_DISAPPEARED,
            INPUT_STATUS_CHANGED,
        }:
            return
        pages = self.db.get_run_input_pages(input_id)
        if not pages:
            self.db.update_run_input(
                input_id,
                status=INPUT_STATUS_PENDING,
                disposition=DISPOSITION_PENDING,
                pages_registered=0,
                pages_processed=0,
                pages_failed=0,
            )
            return
        statuses: list[str] = []
        processed = 0
        failed = 0
        for page in pages:
            run_page = (
                self.db.get_run_page_by_uid(str(row["run_id"]), str(page["page_uid"]))
                if page["run_page_id"] is None
                else self.db.conn.execute(
                    "SELECT * FROM run_pages WHERE run_page_id = ?",
                    (page["run_page_id"],),
                ).fetchone()
            )
            status = str(run_page["status"]) if run_page is not None else "pending"
            statuses.append(status)
            if status in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED):
                processed += 1
            elif status == PAGE_FAILED:
                failed += 1
            self.db.update_run_input_page(
                input_id=input_id,
                page_index=int(page["page_index"]),
                disposition=self._input_page_disposition(
                    status, bool(page["reused"])
                ),
                reason=page["reason"],
            )
        if any(s in (PAGE_PENDING, PAGE_PROCESSING) for s in statuses):
            status = INPUT_STATUS_PENDING
            disposition = DISPOSITION_PENDING
        elif failed and not processed:
            status = INPUT_STATUS_FAILED
            disposition = DISPOSITION_FAILED
        elif failed:
            status = INPUT_STATUS_PROCESSED_WITH_LIMITS
            disposition = disposition_for_status(status)
        else:
            status = INPUT_STATUS_PROCESSED
            disposition = disposition_for_status(status)
        self.db.update_run_input(
            input_id,
            status=status,
            disposition=disposition,
            pages_registered=len(pages),
            pages_processed=processed,
            pages_failed=failed,
        )

    def _refresh_inputs_for_run_file(self, run_file_id: int) -> None:
        row = self.db.conn.execute(
            "SELECT run_id FROM run_files WHERE run_file_id = ?", (run_file_id,)
        ).fetchone()
        if row is None:
            return
        for item in self.db.conn.execute(
            "SELECT input_id FROM run_inputs WHERE run_id = ? AND run_file_id = ?",
            (row["run_id"], run_file_id),
        ):
            self._refresh_input_status(str(item["input_id"]))

    def _refresh_all_inputs(self, run_id: str) -> None:
        for item in self.db.get_run_inputs(run_id):
            self._refresh_input_status(str(item["input_id"]))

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
        current = {f.rel_path: f for f in result.files}
        # New PDFs or changed readable PDF bytes would silently change the
        # registered collection, so they still refuse the resume. A removed or
        # newly unreadable file is an isolated input failure: it is marked with a
        # truthful terminal disposition and the remaining independent inputs
        # continue.
        content_changed = [
            rel for rel in diff.changed
            if current.get(rel) is not None
            and current[rel].readable
            and current[rel].sha256 is not None
        ]
        if diff.added or content_changed:
            self.db.add_event(run_id, "manifest_changed", diff.describe())
            raise ManifestChangedError(run_id, diff)
        removed = self._apply_manifest_removals(run_id, diff, current)
        self._reconcile_unsupported_inputs(run_id, result)
        if removed or diff.changed:
            self.db.add_event(
                run_id,
                "manifest_input_failures",
                f"removed={len(removed)} unreadable={len(diff.changed)}",
            )
        self.db.add_event(run_id, "resume", "manifest verified")
        return self.process(run_id, limit=limit)

    def _apply_manifest_removals(
        self,
        run_id: str,
        diff: disc.ManifestDiff,
        current: dict[str, disc.DiscoveredFile],
    ) -> list[str]:
        """Mark removed/newly-unreadable PDF inputs, never silently dropping them."""

        handled: list[str] = []
        for rel_path in list(diff.removed) + list(diff.changed):
            run_file = self.db.get_run_file_by_path(run_id, rel_path)
            if run_file is None:
                continue
            if str(run_file["status"]) in (FILE_CHANGED, FILE_FAILED, FILE_UNREADABLE):
                continue
            entry = current.get(rel_path)
            if rel_path in diff.removed or entry is None:
                reason = "source file disappeared after selection"
                input_status = INPUT_STATUS_DISAPPEARED
            else:
                reason = entry.error or "source file became unreadable after selection"
                input_status = INPUT_STATUS_UNREADABLE
            self.db.update_run_file_status(
                int(run_file["run_file_id"]), FILE_CHANGED, first_error=reason
            )
            self.db.add_error(
                run_id,
                STAGE_OPEN,
                "source_input_failed",
                reason,
                run_file_id=int(run_file["run_file_id"]),
            )
            for rp in self.db.get_run_pages_for_file(int(run_file["run_file_id"])):
                if rp["status"] in (PAGE_PENDING, PAGE_PROCESSING):
                    self.db.mark_run_page_failed(rp["run_page_id"])
            for item in self.db.get_run_inputs(run_id):
                if int(item["run_file_id"] or -1) != int(run_file["run_file_id"]):
                    continue
                self.db.update_run_input(
                    str(item["input_id"]),
                    status=input_status,
                    disposition=disposition_for_status(input_status),
                    reason=reason,
                )
                for page in self.db.get_run_input_pages(str(item["input_id"])):
                    self.db.update_run_input_page(
                        input_id=str(item["input_id"]),
                        page_index=int(page["page_index"]),
                        disposition="failed",
                        reason=reason,
                    )
            handled.append(rel_path)
        return handled

    def _reconcile_unsupported_inputs(
        self, run_id: str, result: disc.DiscoveryResult
    ) -> None:
        """Add new unsupported occurrences and mark vanished ones explicitly."""

        existing = {
            str(row["rel_path"]): row
            for row in self.db.get_run_inputs(run_id)
            if str(row["kind"]) == INPUT_KIND_UNSUPPORTED
        }
        current_paths = {entry.rel_path for entry in result.unsupported}
        ordinal = max(
            (
                int(row["ordinal"])
                for row in self.db.get_run_inputs(run_id)
            ),
            default=-1,
        ) + 1
        for entry in result.unsupported:
            if entry.rel_path in existing:
                continue
            input_id = input_occurrence_id(
                run_id, entry.rel_path, INPUT_KIND_UNSUPPORTED
            )
            self._add_input(
                run_id, input_id, ordinal, entry, INPUT_KIND_UNSUPPORTED,
                status=INPUT_STATUS_UNSUPPORTED,
                reason="unsupported file type (not a PDF drawing)",
            )
            ordinal += 1
        for rel_path, row in existing.items():
            if rel_path in current_paths:
                continue
            if str(row["status"]) == INPUT_STATUS_DISAPPEARED:
                continue
            reason = "unsupported input disappeared after selection"
            self.db.update_run_input(
                str(row["input_id"]),
                status=INPUT_STATUS_DISAPPEARED,
                disposition=disposition_for_status(INPUT_STATUS_DISAPPEARED),
                reason=reason,
            )

    def _requeue_stale_geometry(self, run_id: str) -> int:
        """Re-queue extracted pages whose persisted geometry is not current.

        The source bytes can be unchanged while the geometry extractor gains a
        rule that changes the admitted evidence (for example the thin dimension
        chains added in extractor 2.1.0). A deliberate Full Review of an existing
        project does not re-run run discovery, so without this revalidation the
        old geometry would be reused and the new comparison would silently see
        no chains. Only pages already extracted with an older *persisted*
        geometry version are re-queued; pending, processing, failed and
        no-vector-geometry pages keep their own state.
        """
        stale: list = []
        for run_page in self.db.get_run_pages(run_id):
            if run_page["status"] not in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED):
                continue
            page_uid = str(run_page["page_uid"])
            version = self.db.get_page_geometry_version(page_uid)
            if version is None:
                # No geometry row: either a page with no native strokes or a
                # rotated page extracted before 2.2.0, when rotation was a hard
                # skip. Only the latter has evidence that the current extractor
                # would add; unrotated no-vector pages keep their state.
                page_row = self.db.get_page(page_uid)
                try:
                    rotation = int(page_row["rotation"] or 0) if page_row else 0
                except (KeyError, IndexError, TypeError, ValueError):
                    rotation = 0
                if rotation == 0:
                    continue
            if str(version) == TAGGED_DIMENSION_EXTRACTOR_VERSION:
                continue
            stale.append(run_page)
        if not stale:
            return 0
        with self.db.transaction() as cur:
            for run_page in stale:
                cur.execute(
                    "UPDATE run_pages SET status = ?, claimed_at = NULL, "
                    "completed_at = NULL, reused = 0 WHERE run_page_id = ?",
                    (PAGE_PENDING, run_page["run_page_id"]),
                )
                cur.execute(
                    "UPDATE pages SET extraction_status = ? WHERE page_uid = ?",
                    (PAGE_PENDING, run_page["page_uid"]),
                )
                # Derived index evidence (annotations, chains) was computed from
                # the old geometry. Force the normal index pass to rebuild it
                # rather than treating the page as complete under the same rule
                # version.
                cur.execute(
                    "UPDATE index_states SET status = ?, claimed_at = NULL, "
                    "error = NULL WHERE run_id = ? AND page_uid = ?",
                    (INDEX_PENDING, run_id, run_page["page_uid"]),
                )
        return len(stale)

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

        # Revalidate derived geometry on every processing pass. This is the
        # existing-run path taken by a deliberate Full Review; it must not keep
        # evidence produced by an older extractor merely because the source
        # bytes match.
        requeued_stale = self._requeue_stale_geometry(run_id)
        if requeued_stale:
            self.db.add_event(
                run_id,
                "geometry_revalidation",
                f"requeued {requeued_stale} page(s) with stale geometry",
            )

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
            self._invalidate_file(
                run_id, run_file, "file disappeared after discovery",
                input_status=INPUT_STATUS_DISAPPEARED,
            )
            return False
        try:
            current = disc.sha256_file(abs_path)
        except OSError as exc:
            self._invalidate_file(
                run_id, run_file, f"re-hash failed: {exc}",
                input_status=INPUT_STATUS_UNREADABLE,
            )
            return False
        if current != run_file["sha256"]:
            self._invalidate_file(
                run_id,
                run_file,
                f"content changed after discovery (was {run_file['sha256'][:12]}..., now {current[:12]}...)",
                input_status=INPUT_STATUS_CHANGED,
            )
            return False
        return True

    def _invalidate_file(
        self,
        run_id: str,
        run_file,
        reason: str,
        *,
        input_status: str = INPUT_STATUS_CHANGED,
    ) -> None:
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
        for item in self.db.get_run_inputs(run_id):
            if int(item["run_file_id"] or -1) != int(run_file["run_file_id"]):
                continue
            self.db.update_run_input(
                str(item["input_id"]),
                status=input_status,
                disposition=disposition_for_status(input_status),
                reason=reason,
            )
            for page in self.db.get_run_input_pages(str(item["input_id"])):
                self.db.update_run_input_page(
                    input_id=str(item["input_id"]),
                    page_index=int(page["page_index"]),
                    disposition="failed",
                    reason=reason,
                )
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
            # A zero-page file is registered as FILE_FAILED at discovery. Do not
            # reset it to pending (the old early return left the run "complete"
            # with an unaccounted zero-page PDF).
            self._refresh_inputs_for_run_file(run_file_id)
            return
        statuses = [p["status"] for p in pages]
        if any(s in (PAGE_PENDING, PAGE_PROCESSING) for s in statuses):
            new_status = FILE_PENDING
        elif any(s == PAGE_FAILED for s in statuses):
            new_status = FILE_FAILED
        else:
            new_status = FILE_EXTRACTED
        self.db.update_run_file_status(run_file_id, new_status)
        self._refresh_inputs_for_run_file(run_file_id)

    def _finalize_run_status(self, run_id: str) -> str:
        run = self.db.get_run(run_id)
        self._refresh_all_inputs(run_id)
        counts = self.db.count_run_pages_by_status(run_id)
        incomplete = counts.get(PAGE_PENDING, 0) + counts.get(PAGE_PROCESSING, 0)
        if incomplete > 0:
            self.db.update_run(run_id, status=RUN_RUNNING)
            return RUN_RUNNING
        file_counts = self.db.count_run_files_by_status(run_id)
        input_pending = sum(
            1 for item in self.db.get_run_inputs(run_id)
            if not is_terminal_input_status(str(item["status"]))
        )
        problem = (
            counts.get(PAGE_FAILED, 0) > 0
            or file_counts.get(FILE_FAILED, 0) > 0
            or file_counts.get(FILE_CHANGED, 0) > 0
            or file_counts.get(FILE_UNREADABLE, 0) > 0
            or input_pending > 0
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
        from .input_accountability import reconcile_inputs

        reconciliation = reconcile_inputs(self.db, run_id)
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
            "total_bytes": sum(
                int(row["size_bytes"] or 0)
                for row in self.db.get_run_files(run_id)
            ),
            "page_states": page_counts,
            "file_states": file_counts,
            "spans": self.db.count_run_spans(run_id),
            "reused_pages": self.db.count_reused_run_pages(run_id),
            "errors": len(self.db.get_errors(run_id)),
            # Truthful occurrence-level accountability. ``total_files`` and
            # ``total_pages`` above remain the legacy content/page counts used by
            # existing consumers; the reconciliation object is the Core 2
            # occurrence-level authority.
            "reconciliation": reconciliation,
            "inventory": {
                "total_files": reconciliation["pdf_occurrences"],
                "total_pages": reconciliation["unique_evidence_pages"],
                "processed_pages": int(page_counts.get(PAGE_EXTRACTED, 0))
                + int(page_counts.get(PAGE_ALTERNATIVE_REQUIRED, 0)),
                "incomplete_pages": int(page_counts.get(PAGE_PENDING, 0))
                + int(page_counts.get(PAGE_PROCESSING, 0)),
                "alternative_required_pages": int(
                    page_counts.get(PAGE_ALTERNATIVE_REQUIRED, 0)
                ),
                "failed_pages": int(page_counts.get(PAGE_FAILED, 0)),
                "page_states": page_counts,
                "file_states": file_counts,
                "reconciliation": reconciliation,
            },
        }
