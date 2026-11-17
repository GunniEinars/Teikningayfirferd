"""Experimental Stage 3 native/OCR integration for the indexing pipeline.

The integration is deliberately a *thin orchestration layer* over the already
qualified Stage 1 OCR engine/store and the Stage 2 native parsers:

1. inspect the stored native page signals;
2. ask :mod:`bim_engine.ocr_policy` whether and where OCR is required;
3. render only the planned regions/tiles with the existing renderer;
4. run the local OCR engine with a bounded cache and resource budget;
5. persist raw observations in the isolated ``ocr_*`` tables;
6. record truthful read coverage separately from task completion;
7. fuse native and OCR observations through :mod:`bim_engine.ocr_fusion` and
   return the same :class:`TextRun` sequence the native path already uses.

No provider is called. No API key is required. Enabling this module requires
both the Stage 1 master flag and the Stage 3 fusion flag.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import stat as stat_module
import time
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .analysis_coverage import (
    CoverageSummary,
    build_coverage_summary,
    identity_status_from_evidence,
)
from .config import Config
from .constants import PAGE_EXTRACTED
from .extraction import page_frame_size
from .ocr_engine import (
    OCR_STATUS_EMPTY,
    OcrEngine,
    OcrEngineConfig,
    OcrErrorCode,
    OcrEngineError,
    OcrImage,
    OcrRequest,
    OcrResult,
)
from .ocr_evidence import (
    APPLICABILITY_NOT_EVALUATED,
    ENGINEERING_NOT_EVALUATED,
    IDENTITY_AMBIGUOUS,
    IDENTITY_INSUFFICIENT,
    IDENTITY_NOT_APPLICABLE,
    IDENTITY_NOT_EVALUATED,
    IDENTITY_RESOLVED,
    IDENTITY_UNRESOLVED,
    PAGE_FULLY_ANALYZED,
    PAGE_PARTIALLY_ANALYZED,
    PAGE_UNREAD,
    REGION_INSPECTED_NO_TEXT,
    REGION_NO_TEXT,
    REGION_PENDING,
    REGION_FAILED,
    REGION_UNREAD,
    AnalysisCompleteness,
    OcrObservation,
    compute_completeness,
    observations_from_result,
)
from .ocr_feature import ocr_fusion_enabled, require_ocr_fusion
from .ocr_fusion import (
    FusionResult,
    dedupe_references,
    fuse_native_and_ocr,
    has_axis_contradiction,
)
from .ocr_policy import (
    OcrMode,
    OcrPlan,
    PageSignals,
    RegionRole,
    RegionSignals,
    ambiguity_classes,
    contains_ambiguous_identifier,
    plan_ocr,
)
from .ocr_store import (
    INSPECTION_BLANK,
    INSPECTION_CONTENT_NO_TEXT,
    INSPECTION_NOT_INSPECTED,
    INSPECTION_OCR_FAILED,
    INSPECTION_TEXT,
    OCR_HYPOTHESIS_ACCEPTED,
    OCR_HYPOTHESIS_REJECTED,
    OCR_RUN_COMPLETED,
    OCR_RUN_FAILED,
    OCR_RUN_INTERRUPTED,
    OcrStore,
    generation_id_for,
    ocr_cache_key,
    region_id_for,
    storage_region_key,
)
from .profiles import (
    CollectionIdentityHints,
    ExtractionProfile,
    find_identifier_candidates,
    get_profile,
    titleblock_label_lookup,
)
from .project_files import (
    STATUS_RELINKED,
    STATUS_RESOLVED,
    ProjectFileError,
    resolve_source,
)
from .storage import Database, utcnow
from .textgroups import (
    SpanRef,
    TextRun,
    group_text_runs,
    reading_direction,
    row_direction,
    spans_from_rows,
    text_reliability,
)
from .titleblock import (
    discover_titleblock_hypotheses,
    label_key,
    region_contains,
    select_region,
)
from .visual_rendering import RenderError, open_document, render_region

OCR_INTEGRATION_VERSION = "1.6.0"
RENDER_PIPELINE_VERSION = "bim-render-v1"
MAX_IMAGE_REGION_CANDIDATES = 8
MAX_ROTATION_ATTEMPTS = 4

# Verified source-snapshot lifecycle. Snapshots are immutable copies of the
# bytes whose SHA-256 was verified, so every render/inference call reads from a
# generation that cannot be changed underneath it. They live under the
# app-owned data directory (never beside the user's drawings) and are removed
# when the runtime closes. A process crash cannot run cleanup, so the next OCR
# runtime start performs a bounded, marker-guarded sweep of stale run roots.
SNAPSHOT_ROOT_DIRNAME = "ocr_source_snapshots"
SNAPSHOT_ROOT_PREFIX = "run-"
SNAPSHOT_OWNER_MARKER = ".bim-ocr-snapshot-owner.json"
SNAPSHOT_OWNER_KIND = "bim-ocr-source-snapshot-root"
SNAPSHOT_LAYOUT_VERSION = 1
SNAPSHOT_CLEANUP_MAX_ENTRIES = 64
SNAPSHOT_CLEANUP_MAX_SCAN_BYTES = 8 * 1024 * 1024 * 1024


def _snapshot_base(config: Config) -> Path:
    return Path(config.data_dir) / SNAPSHOT_ROOT_DIRNAME


def _host_identity() -> str:
    """Host label for conservative crash-orphan liveness checks.

    Deliberately avoids the ``socket`` module: the deterministic engine package
    has a standing test that forbids network transports outside the gated
    provider adapter.
    """

    value = os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME")
    if value:
        return str(value)
    try:
        return str(os.uname().nodename)
    except (AttributeError, OSError):
        return ""


def _is_reparse_or_symlink(path: Path) -> bool:
    """True for symlinks, junctions and other reparse points.

    Cleanup never follows these. An unexpected linked entry is preserved rather
    than risk deleting its target.
    """

    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return True
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    reparse = int(getattr(stat_module, "FILE_ATTRIBUTE_REPARSE_POINT", 0) or 0)
    return bool(attributes & reparse)


def _best_effort_private_dir(path: Path) -> None:
    """Apply owner-only permissions where the platform supports them.

    Windows directories inherit the per-user profile ACL; POSIX accepts the
    chmod. Failure is intentionally non-fatal because the snapshot is a cache of
    already-authorized local bytes, not a new authorization boundary.
    """

    try:
        path.chmod(0o700)
    except OSError:
        pass


def _write_owner_marker(root: Path, marker: dict[str, Any]) -> None:
    target = root / SNAPSHOT_OWNER_MARKER
    temporary = root / (SNAPSHOT_OWNER_MARKER + ".tmp")
    temporary.write_text(
        json.dumps(marker, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    os.replace(temporary, target)


def _read_owner_marker(root: Path) -> dict[str, Any] | None:
    path = root / SNAPSHOT_OWNER_MARKER
    if _is_reparse_or_symlink(path) or not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    if not isinstance(value, dict):
        return None
    if value.get("kind") != SNAPSHOT_OWNER_KIND:
        return None
    try:
        layout_version = int(value.get("layout_version") or 0)
    except (TypeError, ValueError):
        return None
    if layout_version != SNAPSHOT_LAYOUT_VERSION:
        return None
    return value


def _pid_alive(pid: int) -> bool:
    """Conservative process-liveness probe.

    A permission failure is treated as alive so a snapshot owned by a process we
    cannot inspect is never reclaimed. On Windows, ``os.kill(pid, 0)`` can
    terminate a process, so the Win32 API is used instead.
    """

    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            import ctypes

            process_query_limited_information = 0x1000
            still_active = 259
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(
                process_query_limited_information, False, int(pid)
            )
            if not handle:
                # Treat only a provably invalid PID as dead. Access-denied and
                # other failures are preserved conservatively.
                error = 0
                try:
                    error = int(ctypes.GetLastError())
                except Exception:
                    error = 0
                return error != 87  # ERROR_INVALID_PARAMETER == no such PID
            try:
                exit_code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return True
                return int(exit_code.value) == still_active
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True


def _marker_age_seconds(marker: dict[str, Any], now: datetime) -> float | None:
    raw = str(marker.get("created_at") or "")
    if not raw:
        return None
    try:
        created = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return max(0.0, (now - created.astimezone(timezone.utc)).total_seconds())


def _bounded_tree_size(root: Path, *, limit: int = SNAPSHOT_CLEANUP_MAX_SCAN_BYTES) -> int:
    total = 0
    stack = [root]
    scanned = 0
    while stack and total <= limit and scanned < 10000:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            scanned += 1
            path = Path(entry.path)
            if _is_reparse_or_symlink(path):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(path)
                else:
                    total += max(0, int(entry.stat(follow_symlinks=False).st_size))
            except OSError:
                continue
    return total


def _remove_owned_tree(root: Path) -> None:
    """Remove one verified snapshot root without following links.

    The caller has already validated the ownership marker and confirmed that the
    path is an ordinary directory directly under the app-owned snapshot base.
    """

    if _is_reparse_or_symlink(root):
        raise OSError("refusing to remove a linked snapshot root")
    for entry in list(os.scandir(root)):
        path = Path(entry.path)
        if _is_reparse_or_symlink(path):
            try:
                os.rmdir(path)
            except OSError:
                try:
                    os.unlink(path)
                except OSError:
                    pass
            continue
        if entry.is_dir(follow_symlinks=False):
            _remove_owned_tree(path)
        else:
            os.unlink(path)
    os.rmdir(root)


def cleanup_stale_snapshot_roots(
    config: Config, *, now: datetime | None = None
) -> dict[str, int]:
    """Boundedly reclaim crash-orphaned snapshots at OCR runtime start.

    Only directories that are directly under the app-owned snapshot base, carry
    our exact ownership marker and whose owning process is not alive (or whose
    age exceeds the configured staleness threshold when the owner cannot be
    checked on this host) are removed. Active runs, unowned directories and
    linked paths are preserved.
    """

    summary = {
        "examined": 0,
        "removed": 0,
        "freed_bytes": 0,
        "preserved_active": 0,
        "preserved_unowned": 0,
        "preserved_recent": 0,
        "errors": 0,
    }
    base = _snapshot_base(config)
    if _is_reparse_or_symlink(base) or not base.is_dir():
        return summary
    try:
        entries = sorted(os.scandir(base), key=lambda entry: entry.name)
    except OSError:
        summary["errors"] += 1
        return summary

    moment = now or datetime.now(timezone.utc)
    current_host = _host_identity()
    for entry in entries[:SNAPSHOT_CLEANUP_MAX_ENTRIES]:
        summary["examined"] += 1
        name = str(entry.name)
        suffix = name[len(SNAPSHOT_ROOT_PREFIX) :] if name.startswith(
            SNAPSHOT_ROOT_PREFIX
        ) else ""
        if not suffix or any(ch not in "0123456789abcdef" for ch in suffix):
            summary["preserved_unowned"] += 1
            continue
        path = Path(entry.path)
        try:
            is_directory = entry.is_dir(follow_symlinks=False)
        except OSError:
            is_directory = False
        if not is_directory or _is_reparse_or_symlink(path):
            summary["preserved_unowned"] += 1
            continue
        marker = _read_owner_marker(path)
        if marker is None or str(marker.get("root_id") or "") != suffix:
            summary["preserved_unowned"] += 1
            continue

        host = str(marker.get("host") or "")
        released = bool(marker.get("released_at"))
        try:
            pid = int(marker.get("pid") or 0)
        except (TypeError, ValueError):
            pid = 0
        if released:
            # The owning runtime closed but could not remove a locked file.
            # This is an orphan even while the process is still alive.
            pass
        elif host == current_host and pid > 0:
            if _pid_alive(pid):
                summary["preserved_active"] += 1
                continue
            # Same host, owner is gone: a crash orphan. Safe to reclaim.
        else:
            age = _marker_age_seconds(marker, moment)
            stale_after = max(0, int(getattr(config, "ocr_snapshot_stale_seconds", 86400)))
            if age is None or age < stale_after:
                summary["preserved_recent"] += 1
                continue

        size = _bounded_tree_size(path)
        try:
            _remove_owned_tree(path)
        except OSError:
            summary["errors"] += 1
            continue
        summary["removed"] += 1
        summary["freed_bytes"] += size
    return summary


def _cleanup_once(runtime: "OcrRuntime") -> None:
    if runtime.snapshot_cleanup_ran:
        return
    runtime.snapshot_cleanup_ran = True
    if not getattr(runtime.config, "ocr_snapshot_cleanup_enabled", True):
        runtime.snapshot_cleanup = {"removed": 0, "preserved_unowned": 0}
        return
    runtime.snapshot_cleanup = cleanup_stale_snapshot_roots(runtime.config)


def _ensure_snapshot_root(runtime: "OcrRuntime") -> Path:
    if runtime._closed:
        raise OcrIntegrationError("the OCR runtime is closed")
    if runtime.snapshot_root is not None:
        return runtime.snapshot_root

    _cleanup_once(runtime)
    base = _snapshot_base(runtime.config)
    base.mkdir(parents=True, exist_ok=True)
    _best_effort_private_dir(base)
    if _is_reparse_or_symlink(base):
        raise OcrIntegrationError(
            "the OCR snapshot directory is a link; refusing to use it"
        )

    root_id = uuid.uuid4().hex
    root = base / f"{SNAPSHOT_ROOT_PREFIX}{root_id}"
    root.mkdir(mode=0o700)
    _best_effort_private_dir(root)
    _write_owner_marker(
        root,
        {
            "kind": SNAPSHOT_OWNER_KIND,
            "layout_version": SNAPSHOT_LAYOUT_VERSION,
            "product": "teikningayfirferd",
            "root_id": root_id,
            "created_at": utcnow(),
            "pid": os.getpid(),
            "host": _host_identity(),
            "analysis_run_id": str(runtime.analysis_run_id or ""),
        },
    )
    runtime.snapshot_root = root
    runtime.snapshot_root_id = root_id
    return root



class OcrIntegrationError(RuntimeError):
    """The integration could not establish a truthful result."""


@dataclass
class OcrRuntime:
    """One bounded OCR engine/store instance reused across an indexing run."""

    db: Database
    config: Config
    store: OcrStore
    engine: Any
    cache_hits: int = 0
    inferences: int = 0
    engine_initializations: int = 0
    renders: int = 0
    rotations_attempted: int = 0
    deskew_attempts: int = 0
    skipped_blank_regions: int = 0
    inspected_regions: int = 0
    render_dpis: list[float] = field(default_factory=list)
    snapshot_root: Path | None = None
    snapshot_root_id: str | None = None
    snapshot_bytes: int = 0
    snapshot_cleanup_ran: bool = False
    snapshot_cleanup: dict[str, int] = field(default_factory=dict)
    snapshots: dict[str, Path] = field(default_factory=dict)
    analysis_run_id: str | None = None
    #: CR6: the consensus evidence from the most recent identity region, used
    #: only to reduce a later title-block prior's rotation search once the page
    #: orientation has already been established. Never evidence by itself.
    last_identity_evidence: dict[str, Any] | None = None
    #: CR29: set by the isolated-engine boundary when one inference exceeded its
    #: hard wall-clock budget. The caller uses it to skip an optional fallback
    #: orientation for the same region (which would only pay for another
    #: timeout) while still allowing later regions to run.
    inference_timeout_this_region: bool = False
    #: CR29 correction: total terminated inferences (including startup
    #: timeouts) for the runtime, used to count actual events rather than one
    #: boolean per region.
    inference_timeouts_total: int = 0
    _closed: bool = False

    def __enter__(self) -> "OcrRuntime":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def close(self) -> None:
        """Release the engine and remove this runtime's own snapshot root.

        Idempotent. A snapshot root is only removed when its ownership marker
        still identifies this exact runtime, so a replaced/unexpected path is
        preserved rather than recursively deleted.
        """

        if self._closed:
            return
        self._closed = True
        close = getattr(self.engine, "close", None)
        if callable(close):
            close()
        root = self.snapshot_root
        root_id = self.snapshot_root_id
        if root is not None:
            marker = _read_owner_marker(root)
            if (
                marker is not None
                and root_id
                and str(marker.get("root_id") or "") == root_id
                and not _is_reparse_or_symlink(root)
            ):
                try:
                    # Mark the root released before attempting removal. If a
                    # locked file prevents immediate deletion, a later bounded
                    # startup sweep can reclaim it without waiting for this
                    # still-alive process to exit.
                    marker["released_at"] = utcnow()
                    _write_owner_marker(root, marker)
                except OSError:
                    pass
                try:
                    _remove_owned_tree(root)
                except OSError:
                    # A crash or a locked file can prevent immediate cleanup.
                    # The next runtime start performs the bounded marker-guarded
                    # sweep; the source SHA-256 verification is never weakened.
                    pass
        self.snapshot_root = None
        self.snapshot_root_id = None
        self.snapshots.clear()
        self.snapshot_bytes = 0

    def metrics(self) -> dict:
        out = {
            "cache_hits": self.cache_hits,
            "inferences": self.inferences,
            "engine_initializations": self.engine_initializations,
            "renders": self.renders,
            "rotations_attempted": self.rotations_attempted,
            "deskew_attempts": self.deskew_attempts,
            "skipped_blank_regions": self.skipped_blank_regions,
            "inspected_regions": self.inspected_regions,
            "render_dpi_min": round(min(self.render_dpis), 3) if self.render_dpis else None,
            "render_dpi_max": round(max(self.render_dpis), 3) if self.render_dpis else None,
        }
        worker_metrics = getattr(self.engine, "worker_metrics", None)
        if callable(worker_metrics):
            try:
                out["inference_worker"] = dict(worker_metrics())
            except Exception as exc:  # metrics must never break indexing
                out["inference_worker"] = {
                    "error": f"{exc.__class__.__name__}: {exc}"
                }
        return out


def build_ocr_runtime(
    db: Database,
    config: Config,
    *,
    engine: Any | None = None,
    analysis_run_id: str | None = None,
) -> OcrRuntime:
    """Create the bounded runtime. The caller owns its lifetime.

    In a qualified frozen build the model directory that is actually loaded is
    resolved from the approved bundled payload (never from a caller-supplied
    override).  A refused override raises before any OCR engine or inference is
    constructed; the caller records the explicit qualification limitation.
    """

    require_ocr_fusion(config)
    from .ocr_feature import OcrModelDirRefused, resolve_ocr_model_dir

    selected_model_dir, refusal = resolve_ocr_model_dir(config)
    if refusal is not None:
        raise OcrModelDirRefused(refusal)
    created_engine = engine is None
    if engine is None:
        engine = OcrEngine(
            OcrEngineConfig(
                model_dir=selected_model_dir,
                num_threads=config.ocr_num_threads,
                inter_op_threads=config.ocr_inter_op_threads,
                max_image_pixels=config.ocr_max_image_pixels,
                min_confidence=config.ocr_min_confidence,
            )
        )
    runtime = OcrRuntime(
        db=db,
        config=config,
        store=OcrStore(db),
        engine=engine,
        analysis_run_id=analysis_run_id,
    )
    # CONSTRUCTION REVIEW-29: the production OCR engine owns its ONNX session in
    # one persistent child process with a hard per-inference deadline. A caller
    # that injects its own engine (tests/qualification harnesses) keeps the
    # direct contract; an explicitly disabled isolation flag also does.
    if created_engine and getattr(config, "ocr_inference_isolation_enabled", True):
        from .ocr_worker import IsolatedOcrEngine

        def _worker_scratch() -> Path:
            root = _ensure_snapshot_root(runtime)
            scratch = root / "inference"
            scratch.mkdir(mode=0o700, exist_ok=True)
            if _is_reparse_or_symlink(scratch):
                raise OcrIntegrationError(
                    "the OCR inference scratch directory is a link; refusing to use it"
                )
            return scratch

        runtime.engine = IsolatedOcrEngine(
            engine,
            timeout_s=float(getattr(config, "ocr_inference_timeout_s", 90.0)),
            startup_timeout_s=float(
                getattr(config, "ocr_inference_startup_timeout_s", 120.0)
            ),
            max_timeouts_per_page=int(
                getattr(config, "ocr_inference_max_timeouts_per_page", 2)
            ),
            max_timeouts_per_run=int(
                getattr(config, "ocr_inference_max_timeouts_per_run", 4)
            ),
            scratch_dir_factory=_worker_scratch,
        )
    if analysis_run_id:
        _record_model_authority(db, analysis_run_id, runtime.engine)
    # App-owned startup sweep: bounded, marker-guarded and conservative. It
    # never deletes an active run, an unowned directory or a linked path.
    _cleanup_once(runtime)
    return runtime


def _record_model_authority(db: Database, run_id: str, engine: Any) -> None:
    """Persist the model-directory authority used by this run (frozen only).

    No schema change: this is a normal run event carrying the selected model
    directory, manifest identity, composite digest and qualification marker
    digest.  It complements the OCR run rows, which already persist the
    manifest id and model digest for every inference.
    """

    from .ocr_feature import is_frozen_build, qualification_build_status

    if not is_frozen_build():
        return
    # Verify the actual bytes against the manifest (and the compiled approval
    # record through the engine's frozen check) before claiming provenance.
    # An invalid bundle raises and never reaches an OCR run.
    engine.verify_models()
    status = qualification_build_status()
    try:
        model_dir = str(engine.config.resolved_model_dir())
        manifest = engine.manifest
        detail = json.dumps(
            {
                "model_dir": model_dir,
                "manifest_id": str(manifest.manifest_id),
                "composite_model_sha256": str(manifest.composite_model_sha256),
                "marker_path": status.marker_path,
                "marker_sha256": status.marker_sha256,
                "models": list(status.models),
            },
            sort_keys=True,
        )
    except Exception:  # provenance must never break native indexing
        return
    try:
        existing = db.get_events(run_id)
    except Exception:
        existing = []
    for row in existing:
        if row["kind"] == "ocr_model_authority" and row["detail"] == detail:
            return
    try:
        db.add_event(run_id, "ocr_model_authority", detail)
    except Exception:
        # A provenance write failure must not abort native or OCR work.
        return


@dataclass
class PageOcrOutcome:
    page_uid: str
    runs: list[TextRun]
    observations: tuple[OcrObservation, ...]
    completeness: AnalysisCompleteness
    plan: OcrPlan | None
    fusion: FusionResult | None
    executed: bool
    cancelled: bool = False
    interrupted: bool = False
    timed_out: bool = False
    truncated: bool = False
    #: CR29: number of individual inferences whose hard wall-clock budget was
    #: exceeded and whose isolated worker was terminated. Zero is the normal
    #: case; a non-zero count always leaves the page partial.
    inference_timeouts: int = 0
    inference_worker: dict[str, Any] = field(default_factory=dict)
    cache_hits: int = 0
    inferences: int = 0
    errors: tuple[str, ...] = ()
    duration_ms: float = 0.0
    reference_duplicates: tuple[dict, ...] = ()
    generation_id: str = ""
    pass_id: str = ""
    identity_status: str = IDENTITY_NOT_EVALUATED
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED
    integration_version: str = OCR_INTEGRATION_VERSION
    skipped_blank_regions: int = 0
    inspected_regions: int = 0
    rotations_attempted: int = 0
    deskew_attempts: int = 0
    renders: int = 0
    render_dpi_min: float | None = None
    render_dpi_max: float | None = None
    # Identity-bearing text evidence only. Body tiles are engineering evidence
    # and may not establish, alter or compete for the printed drawing identity.
    identity_runs: list[TextRun] = field(default_factory=list)
    # CONSTRUCTION REVIEW-27: bounded advisory raster apparatus candidates.
    # These are evidence rows only; they are never comparison or finding input.
    raster_apparatus: tuple[dict[str, Any], ...] = ()
    raster_apparatus_summary: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "integration_version": self.integration_version,
            "page_uid": self.page_uid,
            "executed": self.executed,
            "cancelled": self.cancelled,
            "interrupted": self.interrupted,
            "timed_out": self.timed_out,
            "truncated": self.truncated,
            "inference_timeouts": int(self.inference_timeouts),
            "inference_worker": dict(self.inference_worker),
            "generation_id": self.generation_id,
            "pass_id": self.pass_id,
            "identity_status": self.identity_status,
            "identity_applicability": self.identity_applicability,
            "plan": self.plan.to_dict() if self.plan is not None else None,
            "completeness": self.completeness.to_dict(),
            "observation_count": len(self.observations),
            "fusion": self.fusion.summary() if self.fusion is not None else None,
            "cache_hits": self.cache_hits,
            "inferences": self.inferences,
            "skipped_blank_regions": self.skipped_blank_regions,
            "inspected_regions": self.inspected_regions,
            "rotations_attempted": self.rotations_attempted,
            "deskew_attempts": self.deskew_attempts,
            "renders": self.renders,
            "render_dpi_min": self.render_dpi_min,
            "render_dpi_max": self.render_dpi_max,
            "errors": list(self.errors),
            "reference_duplicates": list(self.reference_duplicates),
            "duration_ms": round(self.duration_ms, 3),
            "raster_apparatus": dict(self.raster_apparatus_summary),
        }


def coverage_summary(
    db: Database,
    run_id: str,
    *,
    pass_id: str | None = None,
    config: Config | None = None,
    task_complete: bool | None = None,
    engineering_rules: str = "not_run",
    findings_total: int | None = None,
) -> CoverageSummary:
    enabled = ocr_fusion_enabled(config) if config is not None else None
    return build_coverage_summary(
        db,
        run_id,
        pass_id=pass_id,
        task_complete=task_complete,
        engineering_rules=engineering_rules,
        findings_total=findings_total,
        feature_enabled=enabled,
    )


# ---------------------------------------------------------------------------
# Page inspection
# ---------------------------------------------------------------------------


def _page_warnings(page: Any) -> tuple[str, ...]:
    raw = page["warnings"] if "warnings" in page.keys() else None
    if not raw:
        return ()
    try:
        decoded = json.loads(raw)
    except (TypeError, ValueError):
        return (str(raw),)
    return tuple(str(item) for item in decoded if item)


def _verified_source_path(
    db: Database, run_id: str, source: dict[str, Any]
) -> Path:
    """Resolve and verify the registered source before any OCR evidence write.

    ``resolve_source`` validates registration, containment in the authorized
    root, and the stored SHA-256/size. This prevents OCR text from a changed file
    being attributed to the original source hash.
    """

    rel_path = str(source["rel_path"])
    try:
        resolved = resolve_source(db, run_id, rel_path)
    except ProjectFileError as exc:
        raise OcrIntegrationError(
            f"source {rel_path!r} could not be verified: {exc}"
        ) from exc
    if resolved.status not in (STATUS_RESOLVED, STATUS_RELINKED) or not resolved.abs_path:
        raise OcrIntegrationError(
            f"source {rel_path!r} is not verified ({resolved.status}): "
            f"{resolved.detail}"
        )
    expected = str(source["sha256"])
    if resolved.sha256 and str(resolved.sha256) != expected:
        raise OcrIntegrationError(
            f"source {rel_path!r} changed since discovery: expected "
            f"{expected[:12]}..., observed {str(resolved.sha256)[:12]}..."
        )
    return Path(resolved.abs_path)


def _source_context(db: Database, run_id: str, page_uid: str) -> dict[str, Any] | None:
    row = db.conn.execute(
        """
        SELECT rp.page_index, rf.rel_path, r.source_root, p.sha256, p.width_pt,
               p.height_pt, p.rotation, p.extraction_status, p.char_count,
               p.requires_alternative, p.warnings, p.text_block_count,
               p.image_block_count, p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN runs r ON r.run_id = rp.run_id
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ? AND rp.page_uid = ?
        """,
        (run_id, page_uid),
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def _image_blocks(db: Database, page_uid: str) -> tuple[dict[str, float], ...]:
    rows = db.conn.execute(
        "SELECT block_no, x0, y0, x1, y1 FROM text_blocks "
        "WHERE page_uid = ? AND block_type = 1 ORDER BY block_no",
        (page_uid,),
    ).fetchall()
    out: list[dict[str, float]] = []
    for row in rows:
        bbox = (
            float(row["x0"] or 0.0),
            float(row["y0"] or 0.0),
            float(row["x1"] or 0.0),
            float(row["y1"] or 0.0),
        )
        if bbox[2] > bbox[0] and bbox[3] > bbox[1]:
            out.append({"block_no": float(row["block_no"]), "bbox": bbox})
    return tuple(out)


def _area(box: Sequence[float]) -> float:
    return max(0.0, float(box[2]) - float(box[0])) * max(
        0.0, float(box[3]) - float(box[1])
    )


def _intersection_area(a: Sequence[float], b: Sequence[float]) -> float:
    ix = max(0.0, min(float(a[2]), float(b[2])) - max(float(a[0]), float(b[0])))
    iy = max(0.0, min(float(a[3]), float(b[3])) - max(float(a[1]), float(b[1])))
    return ix * iy


def _image_coverage(
    blocks: Sequence[dict[str, float]],
    page_width: float,
    page_height: float,
    region: Sequence[float] | None = None,
) -> float:
    window = (
        0.0,
        0.0,
        float(page_width),
        float(page_height),
    ) if region is None else tuple(float(v) for v in region)
    area = _area(window)
    if area <= 0:
        return 0.0
    covered = sum(_intersection_area(block["bbox"], window) for block in blocks)
    return max(0.0, min(1.0, covered / area))


def _scan_metadata(db: Database, source_sha256: str) -> bool:
    row = db.conn.execute(
        "SELECT creator, producer, metadata_json FROM source_files WHERE sha256 = ?",
        (source_sha256,),
    ).fetchone()
    if row is None:
        return False
    haystack = " ".join(
        str(row[key] or "") for key in ("creator", "producer")
    ).lower()
    if not haystack:
        try:
            meta = json.loads(row["metadata_json"] or "{}")
            haystack = " ".join(
                str(meta.get(key, "")) for key in ("creator", "producer")
            ).lower()
        except (TypeError, ValueError):
            haystack = ""
    return any(token in haystack for token in ("scan", "scanner", "xerox", "epson", "canon"))


def _most_common_direction(spans: Sequence[SpanRef]) -> tuple[float, float] | None:
    counts: dict[tuple[float, float], int] = {}
    for span in spans:
        key = (
            1.0 if span.direction_x is None else round(float(span.direction_x), 3),
            0.0 if span.direction_y is None else round(float(span.direction_y), 3),
        )
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return None
    return max(counts, key=lambda key: (counts[key], key))


def _region_signals(
    *,
    page_uid: str,
    region_id: str,
    role: RegionRole,
    bbox: tuple[float, float, float, float],
    native_spans: Sequence[SpanRef],
    image_blocks: Sequence[dict[str, float]],
    page_width: float,
    page_height: float,
    rotation: float,
) -> RegionSignals:
    subset = [
        span
        for span in native_spans
        if region_contains(bbox, span.cx, span.cy)
    ]
    text = " ".join(span.text for span in subset)
    ambiguity = ()
    # Only an identifier-like span can create identifier ambiguity. Concatenating
    # the whole region would let an ordinary label word ("REVISION", "NOTES")
    # count as a confusable identifier.
    identifier_text = " ".join(
        span.text for span in subset if contains_ambiguous_identifier(span.text)
    )
    if identifier_text and contains_ambiguous_identifier(identifier_text):
        ambiguity = tuple(cls.code for cls in ambiguity_classes(identifier_text))
    reliability = text_reliability(text)
    return RegionSignals(
        region_id=region_id,
        role=role,
        bbox=bbox,
        native_char_count=sum(len(span.text) for span in subset),
        native_span_count=len(subset),
        image_coverage_ratio=_image_coverage(
            image_blocks, page_width, page_height, bbox
        ),
        low_contrast=False,
        rotation=rotation,
        native_direction=_most_common_direction(subset),
        text_ambiguity=ambiguity,
        native_text_reliable=bool(reliability["reliable"]),
        native_text_quality=float(reliability["lexical_ratio"]),
    )


def _dedupe_regions(
    regions: Sequence[tuple[str, RegionRole, tuple[float, float, float, float], str]],
) -> list[tuple[str, RegionRole, tuple[float, float, float, float], str]]:
    out: list[tuple[str, RegionRole, tuple[float, float, float, float], str]] = []

    def family(region_id: str) -> str:
        return "image" if region_id.startswith("image-") else "titleblock"

    for candidate in regions:
        bbox = candidate[2]
        duplicate = False
        for existing in out:
            # A scanned image block and the containing title-block prior are
            # different evidence sources. Keeping both lets the image region
            # require OCR even when it lies inside a broad, well-read title-block
            # region; the identity region itself is still selected separately.
            if family(candidate[0]) != family(existing[0]):
                continue
            other = existing[2]
            if _intersection_area(bbox, other) / max(min(_area(bbox), _area(other)), 1.0) >= 0.60:
                duplicate = True
                break
        if not duplicate:
            out.append(candidate)
    return out


def _role_for_image_region(
    bbox: Sequence[float], page_width: float, page_height: float
) -> RegionRole:
    cx = (float(bbox[0]) + float(bbox[2])) / 2.0
    cy = (float(bbox[1]) + float(bbox[3])) / 2.0
    if cx >= page_width * 0.60 and cy >= page_height * 0.50:
        return RegionRole.TITLE_BLOCK
    if cy >= page_height * 0.62:
        return RegionRole.REFERENCES
    return RegionRole.BODY


def _page_signals(
    *,
    db: Database,
    page_uid: str,
    source: dict[str, Any],
    native_spans: Sequence[SpanRef],
    native_runs: Sequence[TextRun],
    profile: ExtractionProfile,
    lookup: dict[str, str],
    vector_geometry: Sequence[Any] | None = None,
) -> tuple[PageSignals, tuple[dict[str, Any], ...], tuple[dict[str, float], ...]]:
    page_width, page_height = page_frame_size(source)
    image_blocks = _image_blocks(db, page_uid)
    warnings = _page_warnings(source)
    rotation = float(source["rotation"] or 0.0)

    region_candidates: list[tuple[str, RegionRole, tuple[float, float, float, float], str]] = []
    if native_runs:
        hypotheses = discover_titleblock_hypotheses(
            native_runs, page_width, page_height, profile, lookup
        )
        # OCR the single best title-block candidate, not every hypothesis. OCRing
        # overlapping hypotheses would duplicate the same field text and waste
        # inference; the Stage 2 selector already ranks them.
        selected = select_region(hypotheses, page_width, page_height, profile)
        selected_span_count = sum(
            1
            for span in native_spans
            if region_contains(selected.region, span.cx, span.cy)
        )
        # A fallback prior is only a guess. If it has no native text, prefer the
        # actual image block that contains the scanned title block (added below)
        # rather than OCRing an empty geometric guess.
        if selected.kind != "fallback" or selected_span_count:
            region_candidates.append(
                (
                    f"titleblock-{selected.kind}",
                    RegionRole.TITLE_BLOCK,
                    tuple(float(v) for v in selected.region),
                    selected.reason,
                )
            )

    # Mixed-content pages may carry a scanned title block or scanned reference
    # area beside readable native body text. Image-dominant regions with little
    # or no native text are inspected selectively. A raster-only page is left to
    # the policy's bounded full-page/tiled fallback instead of one huge crop.
    if native_spans:
        for index, block in enumerate(image_blocks[:MAX_IMAGE_REGION_CANDIDATES]):
            bbox = tuple(float(v) for v in block["bbox"])
            ratio = _area(bbox) / max(page_width * page_height, 1.0)
            if ratio < 0.01 or ratio > 0.85:
                continue
            role = _role_for_image_region(bbox, page_width, page_height)
            region_candidates.append(
                (
                    f"image-{int(block['block_no'])}-{index}",
                    role,
                    bbox,
                    "image-dominant region beside native text",
                )
            )

    region_candidates = _dedupe_regions(region_candidates)
    region_signals = tuple(
        _region_signals(
            page_uid=page_uid,
            region_id=region_id,
            role=role,
            bbox=bbox,
            native_spans=native_spans,
            image_blocks=image_blocks,
            page_width=page_width,
            page_height=page_height,
            rotation=rotation,
        )
        for region_id, role, bbox, _reason in region_candidates
    )

    signals = PageSignals(
        page_uid=page_uid,
        page_width_pt=page_width or None,
        page_height_pt=page_height or None,
        native_char_count=int(source["char_count"] or 0),
        native_span_count=len(native_spans),
        text_block_count=int(source["text_block_count"] or 0),
        image_block_count=int(source["image_block_count"] or 0),
        vector_path_count=(
            len(vector_geometry)
            if vector_geometry is not None
            else len(db.get_page_geometry(page_uid))
        ),
        image_coverage_ratio=_image_coverage(image_blocks, page_width, page_height),
        rotation=rotation,
        has_text_layer=bool(native_spans),
        scan_metadata=_scan_metadata(db, str(source["sha256"])),
        warnings=warnings,
        regions=region_signals,
    )
    return signals, tuple(
        {
            "region_id": region_id,
            "role": role.value,
            "bbox": [round(float(v), 3) for v in bbox],
            "reason": reason,
        }
        for region_id, role, bbox, reason in region_candidates
    ), image_blocks


# ---------------------------------------------------------------------------
# OCR planning and execution
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PlannedRegion:
    region_key: str
    role: str
    bbox: tuple[float, float, float, float]
    dpi: float
    preprocessing: str
    preprocessing_version: str
    rotation_candidates: tuple[int, ...]
    reason: str


TITLEBLOCK_PRIOR_MAX_PIXELS = 4_000_000
# A raster-only crop has no native direction to infer orientation from. All four
# quarter turns are bounded candidates; the engine scores them and one is
# selected. Tiled/full-page scans use the same bounded set.
RASTER_ROTATION_CANDIDATES = (0, 90, 180, 270)

#: Left edge of the right-hand title-block prior crops, as a fraction of the page width.
#: EV-15B-7: 0.65 clipped the left part of long identifiers on a scan whose block
#: starts at about 0.61 of the width; 0.50 keeps a long label/value line in one crop.
TITLEBLOCK_PRIOR_LEFT_FRACTION = 0.50

#: EV-15B-8F: a page scanned upside down (or a left-edge block after a quarter turn) puts the title
#: block at the left edge, where the right-hand priors never look. Two left-hand priors are planned but
#: run only when the right-hand priors did not already show a title block (at least this many distinct
#: field labels read in title-block regions). Upright scans therefore pay nothing extra.
TITLEBLOCK_LEFT_SKIP_LABELS = 3

#: Share of OCR lines whose box shape agrees with their claimed turn below which a
#: two-turn consensus is not treated as settled (the vertical turns are read too).
ORIENTATION_CONSISTENT_MIN = 0.5
# Identity-bearing title-block regions are read at all four quarter turns even
# when the first pass looks confident. The recogniser can read rotated text at a
# wrong quarter turn with a plausible but wrong value (``101`` vs ``1.01``), so
# the identity value is selected by cross-rotation consensus rather than by a
# single per-region score.
IDENTITY_CONSENSUS_ROTATIONS = (0, 90, 180, 270)
# Deskew is only attempted when the best quarter-turn result is weak. This keeps
# the common native/unrotated path at one inference per region.
DESKEW_FALLBACK_CANDIDATES = (-5.0, 5.0)
WEAK_RESULT_MIN_LINES = 2
WEAK_RESULT_MIN_CONFIDENCE = 0.60
STRONG_RESULT_MIN_CONFIDENCE = 0.82

# Bounded local pre-check. It is intentionally conservative: it skips OCR only
# when the rendered region has essentially no ink at all. A region with sparse
# line work runs OCR once at the upright orientation so thin dimensions and
# small callouts are never discarded by a whitespace heuristic.
PRECHECK_VERSION = "1"
PRECHECK_MAX_SAMPLES = 1_000_000
BLANK_INK_FRACTION = 0.0002
BLANK_EDGE_FRACTION = 0.0005
BLANK_MAX_STD = 12.0
SPARSE_INK_FRACTION = 0.02
SPARSE_EDGE_FRACTION = 0.05


def _titleblock_prior_dpi(
    bbox: tuple[float, float, float, float], requested_dpi: float
) -> float:
    """Cap the broad title-block crop so it cannot dominate OCR time/memory.

    The tiles still inspect the title block at full region DPI; this crop is a
    supplementary complete-line hypothesis, so a lower DPI on A1/A0 remains
    useful while keeping it around 4 Mpx.
    """

    area_pt = _area(bbox)
    if area_pt <= 0:
        return float(requested_dpi)
    cap = math.sqrt(TITLEBLOCK_PRIOR_MAX_PIXELS / area_pt) * 72.0
    return max(100.0, min(float(requested_dpi), cap))


def _expanded_titleblock_bbox(
    bbox: tuple[float, float, float, float],
    frame_width: float,
    frame_height: float,
) -> tuple[float, float, float, float]:
    """Add a bounded margin around a discovered title-block OCR region.

    The native label cluster can be narrower than the title-block grid: the
    drawing-number row may extend one or two cells to the left of the labelled
    issue/date column. A fixed small crop then misses the identity cell entirely.
    The margin is one tenth of the shorter page side (bounded), which is smaller
    than a title-block cell on normal construction sheets.
    """

    x0, y0, x1, y1 = (float(v) for v in bbox)
    margin = max(36.0, min(0.10 * min(frame_width, frame_height), 150.0))
    return (
        max(0.0, x0 - margin),
        max(0.0, y0 - margin),
        min(frame_width, x1 + margin),
        min(frame_height, y1 + margin),
    )


def _planned_regions(
    plan: OcrPlan,
    config: Config,
    *,
    frame_width: float | None = None,
    frame_height: float | None = None,
) -> list[_PlannedRegion]:
    entries: list[_PlannedRegion] = []
    if plan.mode is OcrMode.REGION:
        for region in plan.regions:
            bbox = tuple(float(v) for v in region.bbox)
            if (
                region.role is RegionRole.TITLE_BLOCK
                and frame_width
                and frame_height
            ):
                bbox = _expanded_titleblock_bbox(
                    bbox, float(frame_width), float(frame_height)
                )
            entries.append(
                _PlannedRegion(
                    region_key=f"region-{region.region_id}",
                    role=region.role.value,
                    bbox=bbox,
                    dpi=float(region.dpi),
                    preprocessing=region.preprocessing,
                    preprocessing_version=region.preprocessing_version,
                    rotation_candidates=(tuple(region.rotation_candidates) or (0,))[:MAX_ROTATION_ATTEMPTS],
                    reason=region.reason,
                )
            )
    elif plan.mode is OcrMode.TILED:
        for tile in plan.tiles[: max(0, config.ocr_max_tiles)]:
            entries.append(
                _PlannedRegion(
                    region_key=f"tile-{tile.index}",
                    role=RegionRole.BODY.value,
                    bbox=tuple(float(v) for v in tile.bbox),
                    dpi=float(config.ocr_region_dpi),
                    preprocessing="none",
                    preprocessing_version="ocr-preprocess-1",
                    rotation_candidates=RASTER_ROTATION_CANDIDATES,
                    reason="bounded full-page tile",
                )
            )
    elif plan.mode is OcrMode.FULL_PAGE and plan.full_page_bbox is not None:
        entries.append(
            _PlannedRegion(
                region_key="full-page",
                role=RegionRole.BODY.value,
                bbox=tuple(float(v) for v in plan.full_page_bbox),
                dpi=float(config.ocr_region_dpi),
                preprocessing="none",
                preprocessing_version="ocr-preprocess-1",
                rotation_candidates=RASTER_ROTATION_CANDIDATES,
                reason="full-page fallback",
            )
        )
    # The tile count is bounded separately: a dense A0 sheet legitimately needs
    # more work units than a mixed page with a handful of regions.
    if plan.mode is OcrMode.TILED:
        # A long title-block line can cross a tile boundary and be split into
        # two partial reads. Add one broad right/bottom crop as an additional
        # hypothesis so the complete line is available. This is a bounded region
        # prior, not a fixed title-block template; the shared Stage 2 parsers
        # still decide what the region means.
        full = plan.full_page_bbox
        if full is not None:
            x0, y0, x1, y1 = (float(v) for v in full)
            width = x1 - x0
            height = y1 - y0
            for suffix, prior_bbox, description in (
                (
                    "",
                    (x0 + width * TITLEBLOCK_PRIOR_LEFT_FRACTION, y0 + height * 0.48, x1, y1),
                    "right/bottom",
                ),
                (
                    "-top",
                    (x0 + width * TITLEBLOCK_PRIOR_LEFT_FRACTION, y0, x1, y0 + height * 0.52),
                    "right/top",
                ),
            ):
                entries.append(
                    _PlannedRegion(
                        region_key=f"titleblock-prior{suffix}",
                        role=RegionRole.TITLE_BLOCK.value,
                        bbox=prior_bbox,
                        dpi=_titleblock_prior_dpi(
                            prior_bbox, float(config.ocr_region_dpi)
                        ),
                        preprocessing="adaptive_contrast",
                        preprocessing_version="ocr-preprocess-1",
                        rotation_candidates=RASTER_ROTATION_CANDIDATES,
                        reason=(
                            f"{description} title-block region prior for tiled "
                            "raster pages"
                        ),
                    )
                )
        # The title-block priors are the most valuable crops for identity; place
        # them before body tiles so an aggregate pixel budget can never drop
        # them. Both vertical halves of the right edge are evaluated because a
        # quarter-turn scan can put the title block in either half; the shared
        # Stage 2 parsers still decide what each crop means.
        prior = [
            entry for entry in entries if entry.region_key.startswith("titleblock-prior")
        ]
        tiles = [
            entry for entry in entries if not entry.region_key.startswith("titleblock-prior")
        ]
        return prior + tiles
    return entries[: max(0, config.ocr_max_regions)]


def _deferred_left_priors(plan: OcrPlan, config: Config) -> list[_PlannedRegion]:
    """Left/bottom and left/top title-block priors, run only when the right-hand priors found no block."""
    if plan.mode is not OcrMode.TILED or plan.full_page_bbox is None:
        return []
    x0, y0, x1, y1 = (float(v) for v in plan.full_page_bbox)
    width = x1 - x0
    height = y1 - y0
    reach = width * (1.0 - TITLEBLOCK_PRIOR_LEFT_FRACTION)
    entries: list[_PlannedRegion] = []
    for suffix, bbox, description in (
        ("-left", (x0, y0 + height * 0.48, x0 + reach, y1), "left/bottom"),
        ("-left-top", (x0, y0, x0 + reach, y0 + height * 0.52), "left/top"),
    ):
        entries.append(
            _PlannedRegion(
                region_key=f"titleblock-prior{suffix}",
                role=RegionRole.TITLE_BLOCK.value,
                bbox=bbox,
                dpi=_titleblock_prior_dpi(bbox, float(config.ocr_region_dpi)),
                preprocessing="adaptive_contrast",
                preprocessing_version="ocr-preprocess-1",
                rotation_candidates=RASTER_ROTATION_CANDIDATES,
                reason=f"{description} title-block region prior (upside-down or quarter-turn scans)",
            )
        )
    return entries


def _titleblock_labels_seen(observations: Sequence[Any], lookup: Mapping[str, str]) -> int:
    """Distinct title-block field labels read so far in title-block-role regions."""
    keys = set()
    for observation in observations:
        if getattr(observation, "role", None) != RegionRole.TITLE_BLOCK.value:
            continue
        key = label_key(str(getattr(observation, "raw_text", "") or "").strip(), lookup)
        if key:
            keys.add(key)
    return len(keys)


def _titleblock_layout_fit(runs: Sequence[Any], profile: Any, page_width: float, page_height: float) -> int:
    """How many labelled fields were filled from the primary slot with a well-shaped value."""

    from .drawing_identity import _field_value_fits, extract_titleblock

    try:
        titleblock = extract_titleblock(list(runs), profile, page_width, page_height)
    except Exception:  # noqa: BLE001 - a failed trial simply scores zero
        return 0
    fit = 0
    for observation in titleblock.field_observations:
        if not str(observation.method).startswith("titleblock_label_slot"):
            continue
        if observation.evidence.get("adaptive_slot_fallback"):
            continue
        if _field_value_fits(observation.key, observation, profile):
            fit += 1
    return fit


def _fuse_identity_observations(
    native_spans: Sequence[Any],
    observations: Sequence[Any],
    *,
    profile: Any,
    page_width: float,
    page_height: float,
    collection_hints: Any,
    native_runs: Sequence[Any],
) -> FusionResult:
    """Fuse title-block observations; resolve the sign of vertical text from the layout.

    A rotation-tolerant recogniser reads quarter-turn text at applied rotation 0, so
    the stored box gives the text axis but not whether it reads up or down. Both
    signs are tried and the one whose label-to-value slots hold well-shaped values
    wins; a tie keeps the stored-polygon default. Pages with no such contradiction
    take the single historical fusion.
    """

    def fuse(sign: int | None) -> FusionResult:
        return fuse_native_and_ocr(
            native_spans,
            observations,
            profile=profile,
            page_width=page_width,
            page_height=page_height,
            collection_hints=collection_hints,
            native_runs=native_runs,
            vertical_sign=sign,
        )

    default = fuse(None)
    if not any(has_axis_contradiction(observation) for observation in observations):
        return default
    best = default
    best_fit = _titleblock_layout_fit(default.runs, profile, page_width, page_height)
    for sign in (1, -1):
        candidate = fuse(sign)
        fit = _titleblock_layout_fit(candidate.runs, profile, page_width, page_height)
        if fit > best_fit:
            best, best_fit = candidate, fit
    return best


def _engine_identity(engine: Any) -> tuple[str, str, str, str]:
    try:
        manifest = engine.manifest
        return (
            str(manifest.engine_id),
            str(manifest.engine_version),
            str(manifest.manifest_id),
            str(manifest.composite_model_sha256),
        )
    except Exception:
        return (
            str(getattr(engine, "engine_id", "unknown")),
            str(getattr(engine, "engine_version", "unknown")),
            "unknown",
            "0" * 64,
        )


def _renderer_version() -> str:
    try:
        import fitz

        return str(
            getattr(fitz, "__version__", None)
            or getattr(fitz, "VersionBind", None)
            or "unknown"
        )
    except Exception:  # pragma: no cover - renderer absent
        return "unknown"


def _params_hash(config: Config, preprocessing: str, rotations: Sequence[int], dpi: float) -> str:
    payload = {
        "integration_version": OCR_INTEGRATION_VERSION,
        "render_pipeline_version": RENDER_PIPELINE_VERSION,
        # PyMuPDF's rasteriser changes can alter anti-aliasing and therefore
        # recognisable text. It is part of the render-dependent cache identity.
        "renderer_version": _renderer_version(),
        "num_threads": config.ocr_num_threads,
        "inter_op_threads": config.ocr_inter_op_threads,
        "max_image_pixels": config.ocr_max_image_pixels,
        "min_confidence": config.ocr_min_confidence,
        "preprocessing": preprocessing,
        "rotations": list(rotations),
        "dpi": round(float(dpi), 3),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest().upper()


def _adaptive_contrast(pixels: Any) -> Any:
    try:
        import numpy as np
        from PIL import Image, ImageOps
    except ImportError as exc:  # pragma: no cover - OCR stack absent
        raise OcrIntegrationError(
            "Pillow/NumPy are required for adaptive OCR preprocessing"
        ) from exc
    image = Image.fromarray(pixels)
    if image.mode != "L":
        image = image.convert("L")
    image = ImageOps.autocontrast(image)
    # Keep the result 2-D. The engine and adapter explicitly support grayscale
    # pixels; converting back to RGB would allocate two more full-size buffers.
    return np.asarray(image)


def _preprocess(image: OcrImage, preprocessing: str) -> OcrImage:
    if preprocessing in ("", "none"):
        return image
    if preprocessing == "adaptive_contrast":
        gray = _adaptive_contrast(image.pixels)
        return replace(image, pixels=gray, channel_order="gray")
    raise OcrIntegrationError(f"unsupported OCR preprocessing {preprocessing!r}")


def _render_planned_region(
    *,
    doc: Any,
    page_index: int,
    page_uid: str,
    entry: _PlannedRegion,
    config: Config,
) -> tuple[OcrImage, Any]:
    rendered = render_region(
        doc,
        page_index,
        page_uid,
        entry.bbox,
        dpi=float(entry.dpi),
        render_kind="ocr_region",
        max_pixels=config.ocr_max_image_pixels,
    )
    image = OcrImage.from_rendered_image(rendered)
    return _preprocess(image, entry.preprocessing), rendered


@dataclass(frozen=True)
class _RegionCacheContext:
    keys: dict[tuple[int, float], str]
    candidates: tuple[tuple[int, float], ...]
    engine_id: str
    engine_version: str
    manifest_id: str
    model_sha256: str
    params_hash: str


def _region_cache_context(
    runtime: OcrRuntime,
    entry: _PlannedRegion,
    page_uid: str,
    source_sha256: str,
) -> _RegionCacheContext:
    """Build the pre-render cache identity.

    ``render_id`` is intentionally omitted: the render is a deterministic
    function of source hash, clip, requested DPI, preprocessing and the renderer
    version included in ``params_hash``. This lets a warm run discover the cache
    before paying the render/encode/decode cost.
    """

    engine_id, engine_version, manifest_id, model_sha256 = _engine_identity(runtime.engine)
    # The cache identity must describe the same bounded candidate set the
    # executor may use. Identity consensus is no longer forced onto a region
    # that already has a single supported native orientation (see
    # ``_identity_consensus_region``), so the region's own candidates are the
    # authoritative set for every role.
    rotations = (tuple(entry.rotation_candidates) or (0,))[:MAX_ROTATION_ATTEMPTS]
    params_hash = _params_hash(
        runtime.config, entry.preprocessing, rotations, entry.dpi
    )
    # Deskew candidates are appended after the quadrant candidates. They are
    # only executed when the best quarter-turn result is weak, but their cache
    # identity is known up front so a warm cache can satisfy a deskewed pass.
    candidates: list[tuple[int, float]] = [(int(r), 0.0) for r in rotations]
    candidates.extend(
        (int(r), float(d)) for r in rotations for d in DESKEW_FALLBACK_CANDIDATES
    )
    keys = {
        (rotation, deskew): ocr_cache_key(
            source_file_sha256=source_sha256,
            page_uid=page_uid,
            region_key=entry.region_key,
            bbox=entry.bbox,
            rotation=rotation,
            dpi=float(entry.dpi),
            preprocessing=entry.preprocessing,
            preprocessing_version=entry.preprocessing_version,
            engine=engine_id,
            engine_version=engine_version,
            manifest_id=manifest_id,
            model_sha256=model_sha256,
            params_hash=params_hash,
            render_id="",
            deskew_degrees=deskew,
        )
        for rotation, deskew in candidates
    }
    return _RegionCacheContext(
        keys=keys,
        candidates=tuple(candidates),
        engine_id=engine_id,
        engine_version=engine_version,
        manifest_id=manifest_id,
        model_sha256=model_sha256,
        params_hash=params_hash,
    )


def _lookup_cached_region(
    runtime: OcrRuntime, context: _RegionCacheContext
) -> tuple[OcrResult, int, float] | None:
    for rotation, deskew in context.candidates:
        cached = runtime.store.cache_get(context.keys[(rotation, deskew)])
        if cached is not None:
            runtime.cache_hits += 1
            return cached.result, rotation, deskew
    return None


_IDENTIFIER_LIKE = re.compile(r"[A-Za-z]")


def _looks_like_identifier(text: str) -> bool:
    value = text.strip()
    if len(value) < 3 or len(value) > 80:
        return False
    return bool(_IDENTIFIER_LIKE.search(value)) and any(ch.isdigit() for ch in value)


def _label_order_score(result: OcrResult, lookup: dict[str, str] | None) -> float:
    """Whether a title-block label appears before its value in raw OCR order.

    RapidOCR can read 180-degree text correctly while preserving the visual
    (reversed) order. A title block read upright has its label row before the
    identifier row. This is a bounded title-block-specific uprightness signal;
    regions without label/value pairs are neutral.
    """

    if not lookup or not result.lines:
        return 0.5
    ordered = sorted(result.lines, key=lambda line: int(line.line_index))
    label_position: int | None = None
    value_position: int | None = None
    for position, line in enumerate(ordered):
        text = line.raw_text.strip()
        # Only the drawing-number label is evidence about the identifier's
        # upright order; an unrelated SCALE/REVISION label must not rescue a
        # reversed reading.
        if label_position is None and label_key(text, lookup) == "drawing_number":
            label_position = position
        if value_position is None and _looks_like_identifier(text):
            value_position = position
        if label_position is not None and value_position is not None:
            break
    if label_position is None or value_position is None:
        return 0.5
    return 1.0 if label_position < value_position else 0.0


def _label_geometry_score(
    result: OcrResult, lookup: dict[str, str] | None, rotation: int
) -> float:
    """Whether the identifier follows its label in the reading frame of ``rotation``.

    A rotation-tolerant recogniser reads an upright title block equally well at the
    applied quarter turns 0 and 180 (and a sideways one at 90 and 270), so confidence
    alone cannot tell which turn is the true reading direction; picking the wrong one
    reverses the frame in which the label's value slot is searched and the labelled
    identifier is then never found. In the true frame the identifier is on the next
    row below the label (or inline after it). This compares the stored-frame line
    centres: 1.0 when the identifier follows the label in this frame, 0.0 when it
    precedes it, 0.5 when the label or identifier is missing or the geometry is
    ambiguous. It only ranks quarter turns that already read the same text.
    """

    if not lookup or not result.lines:
        return 0.5
    label_line = None
    value_line = None
    for line in sorted(result.lines, key=lambda item: int(item.line_index)):
        text = line.raw_text.strip()
        if label_line is None and label_key(text, lookup) == "drawing_number":
            label_line = line
        elif value_line is None and _looks_like_identifier(text):
            value_line = line
    if label_line is None or value_line is None:
        return 0.5
    lx = (float(label_line.bbox[0]) + float(label_line.bbox[2])) / 2.0
    ly = (float(label_line.bbox[1]) + float(label_line.bbox[3])) / 2.0
    vx = (float(value_line.bbox[0]) + float(value_line.bbox[2])) / 2.0
    vy = (float(value_line.bbox[1]) + float(value_line.bbox[3])) / 2.0
    ux, uy = reading_direction(int(rotation) % 360)
    rx, ry = row_direction(int(rotation) % 360)
    along = (vx - lx) * ux + (vy - ly) * uy
    down = (vx - lx) * rx + (vy - ly) * ry
    row_height = max(
        1.0,
        min(
            abs(float(label_line.bbox[3]) - float(label_line.bbox[1])),
            abs(float(value_line.bbox[3]) - float(value_line.bbox[1])),
        ),
    )
    if down > 0.25 * row_height:
        return 1.0
    if down < -0.25 * row_height:
        return 0.0
    # Same row: the value must follow the label along the reading direction.
    if along > 0:
        return 1.0
    if along < 0:
        return 0.0
    return 0.5


def _orientation_consistency(result: OcrResult) -> float:
    """Fraction of lines whose PDF bbox aspect matches the claimed orientation."""

    if not result.lines:
        return 0.0
    consistent = 0
    for line in result.lines:
        width = abs(float(line.bbox[2]) - float(line.bbox[0]))
        height = abs(float(line.bbox[3]) - float(line.bbox[1]))
        orientation = int(line.orientation) % 360
        if orientation in (0, 180):
            consistent += int(width >= height * 0.8)
        else:
            consistent += int(height >= width * 0.8)
    return consistent / len(result.lines)


def _result_score(
    result: OcrResult, rotation: int, deskew: float, lookup: dict[str, str] | None = None
) -> tuple:
    confidences = [line.confidence for line in result.lines]
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    chars = sum(len(line.raw_text.strip()) for line in result.lines)
    # Order of the tuple: has-text, label geometry, label order, orientation consistency, then
    # confidence and line count. RapidOCR can sometimes read vertical text without pre-rotation
    # while returning a tall line box; that read is real text but its claimed orientation is
    # wrong, which is what the consistency term (after geometry and order) still penalises.
    # EV-15B-8F: the geometric reading-frame test ranks first. The raw-OCR-order test is only a
    # tie-breaker: on a real upside-down title block the true 180-degree read had its value line
    # before the label in OCR order (order 0.0) while its geometry was right (1.0), and the
    # order test alone picked the garbled 0-degree read.
    return (
        1 if result.lines else 0,  # a candidate that read nothing never outranks one that read text
        round(_label_geometry_score(result, lookup, rotation), 3),
        round(_label_order_score(result, lookup), 3),
        round(_orientation_consistency(result), 3),
        round(mean, 4),
        len(result.lines),
        chars,
        -abs(deskew),
        -int(rotation),
    )


def _alnum_ratio(result: OcrResult) -> float:
    text = "".join(line.raw_text for line in result.lines)
    if not text:
        return 0.0
    alnum = sum(1 for ch in text if ch.isalnum())
    return alnum / len(text)


def _is_weak_result(result: OcrResult) -> bool:
    if len(result.lines) < WEAK_RESULT_MIN_LINES:
        return True
    confidences = [line.confidence for line in result.lines]
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    return mean < WEAK_RESULT_MIN_CONFIDENCE


def _is_strong_result(result: OcrResult, lookup: dict[str, str] | None = None) -> bool:
    """A confident, text-like read that does not need other orientations."""

    if len(result.lines) < WEAK_RESULT_MIN_LINES:
        return False
    confidences = [line.confidence for line in result.lines]
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    chars = sum(len(line.raw_text.strip()) for line in result.lines)
    return (
        mean >= STRONG_RESULT_MIN_CONFIDENCE
        and chars >= 4
        and _alnum_ratio(result) >= 0.5
        and _orientation_consistency(result) >= 0.8
        and _label_order_score(result, lookup) >= 0.5
    )


def _is_strong_content(result: OcrResult) -> bool:
    """Whether a read already contains substantial confident text.

    This is the orientation-independent half of :func:`_is_strong_result`.
    ``_orientation_consistency`` compares a line's PDF-space bbox aspect with
    the quarter turn that was applied to the *rendered* image. On a rotated
    page the same read is mapped back into the stored CropBox frame, so the
    bbox aspect does not describe the applied turn and the check fails for the
    upright attempt even when the text was read correctly. The recogniser's
    line-orientation classifier already reads quarter-turn text, so a
    text-rich, high-confidence stage is sufficient evidence to stop paying for
    the remaining quarter turns. Identity regions are excluded by the caller
    and keep the full cross-rotation consensus.
    """

    if len(result.lines) < WEAK_RESULT_MIN_LINES:
        return False
    confidences = [line.confidence for line in result.lines]
    mean = sum(confidences) / len(confidences) if confidences else 0.0
    chars = sum(len(line.raw_text.strip()) for line in result.lines)
    return (
        mean >= STRONG_RESULT_MIN_CONFIDENCE
        and chars >= 4
        and _alnum_ratio(result) >= 0.5
    )


def _staged_rotation_plan(
    rotations: Sequence[int], page_rotation: int
) -> tuple[tuple[int, ...], int]:
    """Order a four-quarter raster plan around the page's display orientation.

    A raster scan has no native text orientation, but the PDF still records how
    the page is intended to be displayed (``/Rotate``). The text in a rotated
    page's stored frame is predominantly vertical, so the two rotations that
    make it readable are the page rotation and its opposite. Try that pair
    first and keep the other two as a bounded fallback. Native and already
    bounded candidate sets are returned unchanged.
    """

    candidates = tuple(int(r) for r in rotations)
    if len(candidates) < 4:
        return candidates, len(candidates)
    primary = int(page_rotation) % 360
    if primary not in candidates:
        primary = 0
    pair = (primary, (primary + 180) % 360)
    if not all(rotation in candidates for rotation in pair):
        return candidates, len(candidates)
    remaining = tuple(
        rotation for rotation in candidates if rotation not in pair
    )
    return pair + remaining, 2

def _identity_consensus_region(entry: _PlannedRegion) -> bool:
    """Whether a title-block region needs cross-rotation identity consensus.

    A native title-block region already carries a supported native text
    direction; ``_rotation_candidates`` encodes it (a single horizontal turn, or
    the two vertical turns). Forcing the full four-quarter search on such a
    region costs two or three extra inferences per region without adding an
    independent orientation hypothesis. Consensus is required only when the
    region itself has more than one plausible orientation (a scanned title
    block with no native direction).
    """

    return (
        str(entry.role) == RegionRole.TITLE_BLOCK.value
        and len(tuple(entry.rotation_candidates)) > 1
    )


def _identity_consensus_key(value: str) -> str:
    """Canonical comparison key for cross-rotation identity agreement.

    Decimal commas/dots and lost whitespace are OCR spelling variance, not a
    different printed identity. The raw reading is preserved on the selected
    OCR line; only this comparison key is folded.
    """

    return "".join(str(value or "").split()).upper().replace(",", ".")


def _identity_rotation_tokens(
    result: OcrResult, profile: ExtractionProfile
) -> list[dict[str, object]]:
    tokens: list[dict[str, object]] = []
    for line in result.lines:
        for candidate in find_identifier_candidates(
            profile, line.raw_text, include_field_grammars=True
        ):
            key = _identity_consensus_key(candidate.value)
            if not key:
                continue
            tokens.append(
                {
                    "value": candidate.value,
                    "key": key,
                    "grammar": candidate.grammar,
                    "confidence": float(line.confidence),
                    "bbox": tuple(float(v) for v in line.bbox),
                    "explicit_separator": bool(
                        re.search(r"[\s/\-]", candidate.value)
                        or re.search(r"[\s/\-]", line.raw_text)
                    ),
                }
            )
    return tokens


def _select_identity_consensus(
    results: Sequence[tuple[int, float, OcrResult]],
    *,
    profile: ExtractionProfile,
    lookup: dict[str, str] | None,
) -> tuple[int, float, OcrResult, dict] | None:
    """Select the cross-rotation identity reading.

    Support is the number of distinct quarter turns that produced the same
    canonical value. A shorter reading that is a strict prefix of an equally
    supported complete reading is treated as a truncated fragment and loses.
    Rotation 0, explicit printed separators and confidence only break ties; no
    model or language prior is involved.
    """

    if len(results) < 2:
        return None
    tokens_by_rotation: dict[int, list[dict[str, object]]] = {}
    groups: dict[str, dict[str, object]] = {}
    for rotation, deskew, result in results:
        tokens = _identity_rotation_tokens(result, profile)
        tokens_by_rotation[int(rotation)] = tokens
        for token in tokens:
            key = str(token["key"])
            group = groups.setdefault(
                key,
                {"rotations": set(), "max_confidence": 0.0, "value": token["value"]},
            )
            group["rotations"].add(int(rotation))  # type: ignore[union-attr]
            confidence = float(token["confidence"])
            if confidence > float(group["max_confidence"]):
                group["max_confidence"] = confidence
                group["value"] = token["value"]
    if not groups:
        return None

    def support(key: str) -> int:
        return len(groups[key]["rotations"])  # type: ignore[arg-type]

    def complete(key: str) -> bool:
        return not any(
            other != key
            and other.startswith(key)
            and support(other) >= support(key)
            for other in groups
        )

    chosen_key = max(
        groups,
        key=lambda key: (
            support(key),
            1 if complete(key) else 0,
            1 if 0 in groups[key]["rotations"] else 0,  # type: ignore[operator]
            float(groups[key]["max_confidence"]),
            len(key),
        ),
    )

    candidates: list[tuple[int, float, OcrResult, dict[str, object]]] = []
    for rotation, deskew, result in results:
        for token in tokens_by_rotation.get(int(rotation), ()):
            if str(token["key"]) != chosen_key:
                continue
            candidates.append((int(rotation), float(deskew), result, token))
    if not candidates:
        return None
    rotation, deskew, result, token = max(
        candidates,
        key=lambda item: (
            1 if item[3]["explicit_separator"] else 0,
            _result_score(item[2], item[0], item[1], lookup),
            1 if item[0] == 0 else 0,
            float(item[3]["confidence"]),
        ),
    )
    evidence = {
        "consensus_key": chosen_key,
        "consensus_value": token["value"],
        "support": support(chosen_key),
        "rotations": sorted(int(r) for r in groups[chosen_key]["rotations"]),  # type: ignore[arg-type]
        "selected_rotation": int(rotation),
        "competing_keys": sorted(key for key in groups if key != chosen_key)[:8],
    }
    return rotation, deskew, result, evidence


def _identity_consensus_conclusive(evidence: Mapping[str, Any]) -> bool:
    """Whether a two-turn identity consensus is strong enough to stop early.

    The page-oriented pair (the page's recorded display rotation and its
    opposite) is evaluated first. If both turns independently produce the same
    well-formed drawing identifier, the remaining two quarter turns are vertical
    relative to that text and cannot add an independent hypothesis.

    This deliberately does not accept a short or ambiguous token: a truncated
    read (for example a 3-character fragment) keeps the full four-quarter search,
    so the cost saving can never turn an incomplete identity into an accepted
    one. The value is only used to decide whether to *stop*; the actual identity
    selection remains the existing consensus/identity pipeline.
    """

    try:
        support = int(evidence.get("support") or 0)
    except (TypeError, ValueError):
        return False
    if support < 2:
        return False
    value = str(evidence.get("consensus_value") or "").strip()
    if len(value) < 4:
        return False
    has_alpha = any(ch.isalpha() for ch in value)
    has_digit = any(ch.isdigit() for ch in value)
    has_separator = any(ch in value for ch in " .-/_")
    return (has_alpha and has_digit) or (has_separator and len(value) >= 5)


def _record_identity_consensus_hypotheses(
    *,
    store: OcrStore,
    region_id: str,
    results: Sequence[tuple[int, float, OcrResult]],
    chosen_key: str,
    profile: ExtractionProfile,
) -> None:
    """Persist each rejected quarter-turn identity reading as audit evidence."""

    for rotation, _deskew, result in results:
        for token in _identity_rotation_tokens(result, profile):
            key = str(token["key"])
            if key == chosen_key:
                continue
            try:
                store.add_hypothesis(
                    region_id=region_id,
                    kind="identity_rotation_observation",
                    raw_text=str(token["value"]),
                    alternatives=(),
                    normalized_value=key,
                    confidence=float(token["confidence"]),
                    status=OCR_HYPOTHESIS_REJECTED,
                    reason=(
                        f"quarter-turn {int(rotation)} reading rejected by "
                        f"identity consensus {chosen_key}"
                    ),
                )
            except Exception:
                # Audit evidence must never turn a successful OCR read into a
                # failure. The selected result still carries the consensus note.
                return


def _run_region_ocr(
    *,
    runtime: OcrRuntime,
    entry: _PlannedRegion,
    image: OcrImage,
    region_id: str,
    source_sha256: str,
    context: _RegionCacheContext,
    lookup: dict[str, str] | None = None,
    rotations_override: Sequence[int] | None = None,
    allow_deskew: bool = True,
    profile: ExtractionProfile | None = None,
    page_rotation: int | None = None,
    identity_orientation_settled: bool = False,
) -> tuple[OcrResult | None, str | None, int, float]:
    results: list[tuple[int, float, OcrResult]] = []
    error: str | None = None

    def attempt(rotation: int, deskew: float) -> bool:
        nonlocal error
        request = OcrRequest(
            image=image,
            region_id=region_id,
            role=entry.role,
            source_file_sha256=source_sha256,
            preprocessing=entry.preprocessing,
            preprocessing_version=entry.preprocessing_version,
            pre_rotation_degrees=int(rotation),
            deskew_degrees=float(deskew),
        )
        runtime.rotations_attempted += 1
        if float(deskew or 0.0):
            runtime.deskew_attempts += 1
        try:
            result = runtime.engine.recognize(request)
        except OcrEngineError as exc:
            if exc.code == OcrErrorCode.INFERENCE_TIMEOUT:
                # CR29: the isolated worker was terminated. This attempt cannot
                # be retried in the same region (that would only buy another
                # timeout); the caller withholds the region and may continue
                # with a later region using a fresh worker. Count the actual
                # termination, not merely the region flag.
                runtime.inference_timeout_this_region = True
                runtime.inference_timeouts_total += 1
            error = exc.to_dict().get("message", str(exc))
            return False
        except Exception as exc:  # fail closed, never claim a read
            error = f"{exc.__class__.__name__}: {exc}"
            return False
        runtime.inferences += 1
        results.append((int(rotation), float(deskew), result))
        return True

    identity_consensus = _identity_consensus_region(entry)
    base_rotations = (
        tuple(rotations_override)
        if rotations_override is not None
        else (tuple(entry.rotation_candidates) or (0,))
    )[:MAX_ROTATION_ATTEMPTS]
    page_turn = int(page_rotation if page_rotation is not None else image.rotation)
    if len(base_rotations) >= 4 and (
        identity_consensus
        or entry.region_key.startswith("tile-")
        or entry.region_key == "full-page"
    ):
        # A full four-quarter candidate set is ordered around the page's
        # recorded display orientation. Both raster body tiles and scanned
        # identity regions try the page-oriented pair first. The recogniser's
        # line-orientation classifier already reads quarter-turn text, so a
        # confident read from one turn is sufficient evidence that the opposite
        # turn cannot change the recognised text; it would only repeat the same
        # detection/recognition cost. A weak stage still searches the remaining
        # two turns.
        rotations, first_stage = _staged_rotation_plan(base_rotations, page_turn)
    else:
        # A native region already has a supported native orientation. Keep its
        # existing bounded candidate contract unchanged.
        rotations, first_stage = base_rotations, len(base_rotations)
    if identity_consensus and identity_orientation_settled and len(rotations) > 2:
        # CR6: an earlier title-block prior on this page already established the
        # page's read orientation with a well-formed consensus. The remaining
        # two turns are the other axis and a duplicated opposite turn; the
        # page-oriented pair still detects a competing identity in this half.
        # The cache candidate set and params hash stay unchanged, so a warm run
        # can still reuse the cold result.
        rotations = tuple(rotations[:2])
        first_stage = min(first_stage, len(rotations))
    for position, rotation in enumerate(rotations):
        if not attempt(int(rotation), 0.0):
            break
        if identity_consensus:
            if first_stage > 1 and position + 1 == first_stage:
                # The page-oriented pair has been read. If both turns agree on
                # a complete, well-formed identifier, the vertical turns cannot
                # add an independent hypothesis. Otherwise keep the full
                # four-quarter search.
                consensus_now = _select_identity_consensus(
                    results,
                    profile=profile or get_profile(None),
                    lookup=lookup,
                )
                if consensus_now is not None and _identity_consensus_conclusive(
                    consensus_now[3]
                ) and max(
                    _orientation_consistency(item[2]) for item in results
                ) >= ORIENTATION_CONSISTENT_MIN:
                    # EV-15B-7: a sideways scan read at 0/180 returns tall boxes
                    # under a horizontal claim (low consistency) even when both
                    # turns agree on the text; the vertical turns then still
                    # need to be read so the true reading direction is recorded.
                    break
            continue
        if position == 0 and _is_strong_result(results[-1][2], lookup):
            # Native/bounded regions already had one supported orientation.
            break
        if first_stage > 1 and position == 0 and _is_strong_content(results[-1][2]):
            # Orientation-independent strong content: the recogniser already
            # reads quarter-turn text, so paying for the opposite page turn
            # cannot change what was recognised enough to justify its cost.
            break
        if first_stage > 1 and position + 1 == first_stage:
            # Both page-oriented quarter turns have been read. If the better of
            # them is already a confident, text-rich result, the two remaining
            # fallback turns cannot change what the existing selection would
            # prefer often enough to justify their cost. A weak stage keeps the
            # full four-quarter search.
            best = max(
                results,
                key=lambda item: _result_score(item[2], item[0], item[1], lookup),
            )
            if _is_strong_content(best[2]) or _is_strong_result(best[2], lookup):
                break

    if not results:
        runtime.last_identity_evidence = None
        return None, error or "OCR failed", rotations[0] if rotations else 0, 0.0

    consensus = None
    if identity_consensus:
        consensus = _select_identity_consensus(
            results,
            profile=profile or get_profile(None),
            lookup=lookup,
        )
    runtime.last_identity_evidence = (
        dict(consensus[3]) if consensus is not None else None
    )
    if consensus is not None:
        best_rotation, best_deskew, best, consensus_evidence = consensus
        note = (
            "identity_consensus:"
            + str(consensus_evidence["consensus_key"])
            + f":support={int(consensus_evidence['support'])}"
            + f":rotations={','.join(str(r) for r in consensus_evidence['rotations'])}"
        )
        best = replace(best, warnings=tuple((*best.warnings, note)))
        _record_identity_consensus_hypotheses(
            store=runtime.store,
            region_id=region_id,
            results=results,
            chosen_key=str(consensus_evidence["consensus_key"]),
            profile=profile or get_profile(None),
        )
    else:
        best_rotation, best_deskew, best = max(
            results, key=lambda item: _result_score(item[2], item[0], item[1], lookup)
        )

    # A skewed scan often still yields a partial horizontal read. Only pay for
    # bounded deskew when that best quarter-turn read is actually weak.
    if (
        allow_deskew
        and _is_weak_result(best)
        and best.lines
        and not runtime.inference_timeout_this_region
    ):
        for deskew in DESKEW_FALLBACK_CANDIDATES:
            if not attempt(int(best_rotation), float(deskew)):
                # A hard timeout or other failed attempt stops the bounded
                # fallback. The earlier validated read is retained; no second
                # worker is terminated for the same region.
                break
        best_rotation, best_deskew, best = max(
            results, key=lambda item: _result_score(item[2], item[0], item[1], lookup)
        )

    try:
        runtime.store.cache_put(
            context.keys[(best_rotation, best_deskew)],
            best,
            source_file_sha256=source_sha256,
            page_uid=image.page_uid,
            region_key=entry.region_key,
            bbox=entry.bbox,
            rotation=best_rotation,
            dpi=float(entry.dpi),
            preprocessing=entry.preprocessing,
            preprocessing_version=entry.preprocessing_version,
            engine=context.engine_id,
            engine_version=context.engine_version,
            manifest_id=context.manifest_id,
            model_sha256=context.model_sha256,
            params_hash=context.params_hash,
        )
    except Exception as exc:  # cache write failure must not fabricate a read
        error = f"cache write failed: {exc.__class__.__name__}: {exc}"
    return best, error, best_rotation, best_deskew


def _apply_page_pixel_budget(
    entries: Sequence[_PlannedRegion], budget: int
) -> tuple[list[_PlannedRegion], bool]:
    """Keep a deterministic prefix of the plan within an aggregate pixel budget."""

    if budget <= 0:
        return list(entries), False
    selected: list[_PlannedRegion] = []
    total = 0.0
    truncated = False
    for entry in entries:
        area_pt = _area(entry.bbox)
        pixels = area_pt * (float(entry.dpi) / 72.0) ** 2
        if selected and total + pixels > budget:
            truncated = True
            continue
        selected.append(entry)
        total += pixels
    return selected, truncated


def _plan_signature(entries: Sequence[_PlannedRegion], *, truncated: bool) -> str:
    payload = {
        "truncated": bool(truncated),
        "entries": [
            {
                "region_key": entry.region_key,
                "role": entry.role,
                "bbox": [round(float(v), 4) for v in entry.bbox],
                "dpi": round(float(entry.dpi), 3),
                "preprocessing": entry.preprocessing,
                "preprocessing_version": entry.preprocessing_version,
                "rotations": [int(r) for r in entry.rotation_candidates],
            }
            for entry in entries
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest().upper()


def _source_stat(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (int(st.st_size), int(st.st_mtime_ns))


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verified_source_snapshot(
    runtime: OcrRuntime, source_path: Path, expected_sha256: str
) -> Path:
    """Copy the verified source into a per-runtime immutable snapshot.

    The snapshot removes the time-of-check/time-of-use gap between the initial
    hash verification and the many render/inference calls: every read is made
    from bytes whose SHA-256 was verified after copying. An in-place change to
    the original source cannot alter the bytes used for inference.
    """

    key = str(expected_sha256).upper()
    cached = runtime.snapshots.get(key)
    if cached is not None and cached.is_file():
        return cached
    root = _ensure_snapshot_root(runtime)
    target = root / f"source-{key[:16]}.pdf"

    try:
        source_info = source_path.stat()
    except OSError as exc:
        raise OcrIntegrationError(
            f"source snapshot could not be created: {exc.__class__.__name__}: {exc}"
        ) from exc
    if not stat_module.S_ISREG(source_info.st_mode):
        raise OcrIntegrationError("the OCR source is not a regular file")

    source_size = max(0, int(source_info.st_size))
    maximum = max(0, int(getattr(runtime.config, "ocr_snapshot_max_bytes", 0)))
    if maximum and runtime.snapshot_bytes + source_size > maximum:
        raise OcrIntegrationError(
            "the OCR source-snapshot byte budget is exhausted "
            f"({runtime.snapshot_bytes + source_size} > {maximum}); "
            "no unverified read was attempted"
        )
    reserve = max(0, int(getattr(runtime.config, "ocr_snapshot_min_free_bytes", 0)))
    try:
        free_bytes = int(shutil.disk_usage(root).free)
    except OSError as exc:
        raise OcrIntegrationError(
            f"the OCR snapshot volume could not be measured: {exc.__class__.__name__}: {exc}"
        ) from exc
    if free_bytes < source_size + reserve:
        raise OcrIntegrationError(
            "insufficient free disk space for the OCR source snapshot "
            f"(need {source_size + reserve} bytes, have {free_bytes}); "
            "no unverified read was attempted"
        )

    before = _source_stat(source_path)
    try:
        shutil.copyfile(source_path, target)
    except OSError as exc:
        try:
            if target.exists() and not _is_reparse_or_symlink(target):
                target.unlink()
        except OSError:
            pass
        raise OcrIntegrationError(
            f"source snapshot could not be created: {exc.__class__.__name__}: {exc}"
        ) from exc
    after = _source_stat(source_path)
    if before is None or after != before:
        try:
            if target.exists() and not _is_reparse_or_symlink(target):
                target.unlink()
        except OSError:
            pass
        raise OcrIntegrationError("source changed while the OCR snapshot was taken")
    actual = _file_sha256(target)
    if actual.upper() != key:
        try:
            if target.exists() and not _is_reparse_or_symlink(target):
                target.unlink()
        except OSError:
            pass
        raise OcrIntegrationError(
            "source snapshot hash does not match the registered source "
            f"(expected {key[:12]}..., observed {actual[:12]}...)"
        )
    runtime.snapshots[key] = target
    runtime.snapshot_bytes += source_size
    return target


def _region_precheck(image: OcrImage) -> dict[str, Any]:
    """Cheap, local blank/sparse pre-check over the rendered region pixels.

    Returns a dict with ``classification`` in ``blank`` / ``sparse`` /
    ``content`` / ``not_inspected`` and measured metrics. The check is
    deliberately conservative and is never used to claim that a drawing is
    complete: it only avoids OCR inference for regions that contain essentially
    no ink. Regions with any visible line work still run OCR.
    """

    try:
        import numpy as np
    except Exception:  # pragma: no cover - NumPy is part of the OCR stack
        return {
            "classification": "not_inspected",
            "reason": "NumPy unavailable",
            "precheck_version": PRECHECK_VERSION,
        }
    try:
        array = np.asarray(image.pixels)
        if array.ndim == 3:
            array = array[:, :, :3].mean(axis=2)
        array = array.astype("float32", copy=False)
        total = int(array.size)
        if total <= 0:
            return {
                "classification": "not_inspected",
                "reason": "empty pixel buffer",
                "precheck_version": PRECHECK_VERSION,
            }
        stride = max(1, int(math.ceil(math.sqrt(total / float(PRECHECK_MAX_SAMPLES)))))
        sample = array[::stride, ::stride]
        if sample.size < 16:
            sample = array
        p10, p50, p90 = (float(v) for v in np.percentile(sample, [10.0, 50.0, 90.0]))
        std = float(sample.std())
        ink_fraction = float(np.mean(np.abs(sample - p50) > 12.0))
        dx = np.abs(np.diff(sample, axis=1)) if sample.shape[1] > 1 else np.zeros((1,))
        dy = np.abs(np.diff(sample, axis=0)) if sample.shape[0] > 1 else np.zeros((1,))
        edge_fraction = float(
            (np.mean(dx > 24.0) if dx.size else 0.0)
            + (np.mean(dy > 24.0) if dy.size else 0.0)
        ) / (2.0 if (dx.size and dy.size) else 1.0)

        # Cheap line-work predictor: text produces many short dark runs, while
        # borders/dimension lines produce long runs. Only used to avoid paying
        # for four rotations on a region that has line work but no text-like
        # structure; a region with any meaningful short-run population remains
        # "content" and keeps all rotation/deskew fallbacks.
        dark = np.abs(sample - p50) > 12.0
        short_pixels = 0
        long_pixels = 0
        for axis in (0, 1):
            moved = np.moveaxis(dark, axis, 1)
            for row in moved:
                if not row.any():
                    continue
                padded = np.concatenate(([False], row, [False])).astype(np.int8)
                changes = np.flatnonzero(np.diff(padded))
                starts, ends = changes[0::2], changes[1::2]
                lengths = ends - starts
                short_pixels += int(lengths[lengths <= 6].sum())
                long_pixels += int(lengths[lengths >= 40].sum())
        dark_pixels = short_pixels + long_pixels
        short_fraction = short_pixels / float(dark_pixels) if dark_pixels else 0.0
        long_fraction = long_pixels / float(dark_pixels) if dark_pixels else 0.0

        if (
            ink_fraction < BLANK_INK_FRACTION
            and edge_fraction < BLANK_EDGE_FRACTION
            and std < BLANK_MAX_STD
        ) or std < 1.0:
            classification = "blank"
        elif ink_fraction < SPARSE_INK_FRACTION and edge_fraction < SPARSE_EDGE_FRACTION:
            classification = "sparse"
        elif long_fraction >= 0.90 and short_fraction <= 0.02:
            classification = "linework"
        else:
            classification = "content"
        return {
            "classification": classification,
            "precheck_version": PRECHECK_VERSION,
            "ink_fraction": round(ink_fraction, 6),
            "edge_fraction": round(edge_fraction, 6),
            "std": round(std, 3),
            "p10": round(p10, 2),
            "p50": round(p50, 2),
            "p90": round(p90, 2),
            "short_run_fraction": round(short_fraction, 6),
            "long_run_fraction": round(long_fraction, 6),
            "sampled": int(sample.size),
            "sample_stride": stride,
        }
    except Exception as exc:  # never let a pre-check decide correctness
        return {
            "classification": "not_inspected",
            "reason": f"{exc.__class__.__name__}: {exc}",
            "precheck_version": PRECHECK_VERSION,
        }


def _inspection_json(precheck: Mapping[str, Any]) -> str:
    return json.dumps(precheck, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _register_planned_regions(
    *,
    store: OcrStore,
    ocr_run_id: str,
    entries: Sequence[_PlannedRegion],
    page_uid: str,
    source_sha256: str,
    generation_id: str,
) -> None:
    for entry in entries:
        store.upsert_region(
            run_id=ocr_run_id,
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            region_key=storage_region_key(entry.region_key, generation_id),
            role=entry.role,
            clip=entry.bbox,
            bbox=entry.bbox,
            rotation=0,
            dpi=entry.dpi,
            preprocessing=entry.preprocessing,
            preprocessing_version=entry.preprocessing_version,
            render_id="",
            status=REGION_PENDING,
            generation_id=generation_id,
        )


def _observation_region_ids(observations: Sequence[OcrObservation]) -> set[str]:
    return {observation.region_id for observation in observations}


def _record_ambiguity_hypotheses(
    store: OcrStore,
    fusion: FusionResult,
) -> None:
    for hypothesis in fusion.ambiguity_hypotheses:
        region_id = str(hypothesis.get("region_id") or "")
        if not region_id:
            continue
        existing = {
            (str(row["kind"]), str(row["raw_text"]))
            for row in store.get_hypotheses(region_id)
        }
        key = ("ambiguous_identifier", str(hypothesis.get("raw_text", "")))
        if key in existing:
            continue
        store.add_hypothesis(
            region_id=region_id,
            kind="ambiguous_identifier",
            raw_text=str(hypothesis.get("raw_text", "")),
            alternatives=tuple(hypothesis.get("variants", ())),
            normalized_value=None,
            confidence=float(hypothesis.get("confidence") or 0.0),
            status="candidate",
            reason=str(hypothesis.get("reason", "confusable characters")),
        )


def identity_status_for(
    *,
    full_identifier: str | None,
    ambiguity: str | None,
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
    evidence: Mapping[str, Any] | None = None,
) -> str:
    """Classify one page's interpretation result without importing identity code.

    The decision is shared with the native indexing path. An admitted competing
    title-block observation is evaluated before ``full_identifier``: a selected
    native identifier remains a selection, not an independently confirmed fact,
    while the conflict is retained as ambiguity.
    """

    return identity_status_from_evidence(
        full_identifier=full_identifier,
        ambiguity=ambiguity,
        identity_applicability=identity_applicability,
        evidence=evidence,
    )


def record_page_interpretation(
    db: Database,
    analysis_run_id: str,
    page_uid: str,
    *,
    full_identifier: str | None,
    ambiguity: str | None,
    identity_applicability: str = APPLICABILITY_NOT_EVALUATED,
    pass_id: str | None = None,
    identity_snapshot: dict[str, Any] | None = None,
    evidence: Mapping[str, Any] | None = None,
) -> AnalysisCompleteness | None:
    """Persist the identity/interpretation dimension for a run-scoped page."""

    status = identity_status_for(
        full_identifier=full_identifier,
        ambiguity=ambiguity,
        identity_applicability=identity_applicability,
        evidence=evidence,
    )
    return OcrStore(db).record_interpretation(
        analysis_run_id=analysis_run_id,
        page_uid=page_uid,
        identity_status=status,
        identity_applicability=identity_applicability,
        pass_id=pass_id,
        identity_snapshot=identity_snapshot,
    )


def integrate_page_ocr(
    db: Database,
    config: Config,
    run_id: str,
    page_uid: str,
    *,
    native_spans: Sequence[SpanRef] | None = None,
    native_runs: Sequence[TextRun] | None = None,
    runtime: OcrRuntime | None = None,
    cancel_check: Callable[[], bool] | None = None,
    collection_hints: CollectionIdentityHints | None = None,
    vector_geometry: Sequence[Any] | None = None,
    pass_id: str | None = None,
) -> PageOcrOutcome:
    """Inspect one page, run selective local OCR and fuse the evidence."""

    require_ocr_fusion(config)
    started = time.perf_counter()
    source = _source_context(db, run_id, page_uid)
    if source is None:
        raise OcrIntegrationError(
            f"page {page_uid} is not part of run {run_id}"
        )
    if db.get_page(page_uid) is None:
        raise OcrIntegrationError(f"page {page_uid} is not stored")
    source_sha256 = str(source["sha256"])

    if native_spans is None:
        native_spans = spans_from_rows(db.get_spans(page_uid))
    native_spans = tuple(native_spans)
    profile = get_profile("auto")
    if native_runs is None:
        native_runs = group_text_runs(native_spans, profile) if native_spans else ()
    native_runs = tuple(native_runs)

    lookup = titleblock_label_lookup(profile)
    signals, _region_plan_evidence, _image_blocks = _page_signals(
        db=db,
        page_uid=page_uid,
        source=source,
        native_spans=native_spans,
        native_runs=native_runs,
        profile=profile,
        lookup=lookup,
        vector_geometry=vector_geometry,
    )
    plan = plan_ocr(signals, max_tiles=config.ocr_max_tiles)
    plan_truncated = bool(plan.truncated) or (
        plan.mode is OcrMode.REGION
        and len(plan.regions) > max(0, config.ocr_max_regions)
    )
    native_complete = (
        str(source["extraction_status"]) == PAGE_EXTRACTED
        and int(source["char_count"] or 0) >= int(config.min_native_text_chars)
    )

    own_runtime = runtime is None
    if runtime is None:
        runtime = build_ocr_runtime(db, config)
    store = runtime.store
    errors: list[str] = []
    ocr_executed = False
    cancelled = False
    interrupted = False
    timed_out = False
    source_changed = False
    observations: tuple[OcrObservation, ...] = ()
    fusion: FusionResult | None = None
    reference_duplicates: tuple[dict, ...] = ()
    page_cache_hits = 0
    page_inferences = 0
    generation_id = ""

    if not plan.required:
        completeness = compute_completeness(
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            native_complete=native_complete,
            ocr_required=False,
            regions=(),
            engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
            extra_reasons=(
                () if native_complete else ("page has no readable native text",)
            ),
        )
        store.record_completeness(
            completeness, analysis_run_id=run_id, pass_id=pass_id
        )
        if own_runtime:
            runtime.close()
        return PageOcrOutcome(
            page_uid=page_uid,
            runs=list(native_runs),
            observations=(),
            completeness=completeness,
            plan=plan,
            fusion=None,
            executed=False,
            errors=(),
            duration_ms=(time.perf_counter() - started) * 1000.0,
            integration_version=OCR_INTEGRATION_VERSION,
            pass_id=str(pass_id or ""),
        )

    page_row = db.get_page(page_uid)
    rotation = int((page_row["rotation"] if page_row is not None else 0) or 0) % 360
    page_width = float(page_row["width_pt"] if page_row is not None else 0.0)
    page_height = float(page_row["height_pt"] if page_row is not None else 0.0)
    if rotation in (90, 270):
        page_width, page_height = page_height, page_width
    entries = _planned_regions(
        plan,
        config,
        frame_width=page_width or None,
        frame_height=page_height or None,
    )
    entries, budget_truncated = _apply_page_pixel_budget(
        entries, config.ocr_page_pixel_budget
    )
    plan_truncated = plan_truncated or budget_truncated
    try:
        page_time_budget = float(getattr(config, "ocr_page_time_budget_s", 0.0) or 0.0)
    except (TypeError, ValueError):
        page_time_budget = 0.0
    page_deadline = started + page_time_budget if page_time_budget > 0 else None
    if not entries:
        completeness = store.recompute_completeness(
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            native_complete=native_complete,
            ocr_required=True,
            engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
            extra_reasons=("OCR was required but no region was planned within the resource limit",),
            analysis_run_id=run_id,
            pass_id=pass_id,
        )
        if own_runtime:
            runtime.close()
        return PageOcrOutcome(
            page_uid=page_uid,
            runs=list(native_runs),
            observations=(),
            completeness=completeness,
            plan=plan,
            fusion=None,
            executed=False,
            errors=("no OCR region planned",),
            duration_ms=(time.perf_counter() - started) * 1000.0,
            pass_id=str(pass_id or ""),
        )

    engine_id, engine_version, manifest_id, model_sha256 = _engine_identity(runtime.engine)
    plan_signature = _plan_signature(entries, truncated=plan_truncated)
    generation_id = generation_id_for(
        analysis_run_id=run_id,
        page_uid=page_uid,
        source_file_sha256=source_sha256,
        plan_signature=plan_signature,
        engine=engine_id,
        engine_version=engine_version,
        manifest_id=manifest_id,
        model_sha256=model_sha256,
        renderer_version=_renderer_version(),
    )

    # Source integrity is established before any durable OCR run/region row is
    # created. A changed, missing or misregistered file therefore leaves no
    # pending evidence attributed to the original hash.
    source_path: Path | None = None
    source_stat: tuple[int, int] | None = None
    doc = None
    try:
        source_path = _verified_source_path(db, run_id, source)
        source_stat = _source_stat(source_path)
        if source_stat is None:
            raise OcrIntegrationError("source disappeared before OCR")
        # Render from bytes whose SHA-256 was verified after copying. This closes
        # the time-of-check/time-of-use gap for the whole page, including
        # concurrent in-place replacement during later regions.
        snapshot = _verified_source_snapshot(runtime, source_path, source_sha256)
        doc = open_document(snapshot)
        if _source_stat(source_path) != source_stat:
            raise OcrIntegrationError(
                "source changed while it was being opened for OCR"
            )
    except (OcrIntegrationError, OSError, RenderError) as exc:
        errors.append(str(exc))
        if doc is not None:
            doc.close()
            doc = None
        completeness = store.recompute_completeness(
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            native_complete=native_complete,
            ocr_required=True,
            engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
            extra_reasons=tuple(errors),
            analysis_run_id=run_id,
            generation_id=generation_id,
            identity_required=True,
            identity_status=IDENTITY_UNRESOLVED,
            pass_id=pass_id,
        )
        if own_runtime:
            runtime.close()
        return PageOcrOutcome(
            page_uid=page_uid,
            runs=list(native_runs),
            observations=(),
            completeness=completeness,
            plan=plan,
            fusion=None,
            executed=False,
            errors=tuple(errors),
            duration_ms=(time.perf_counter() - started) * 1000.0,
            generation_id=generation_id,
            integration_version=OCR_INTEGRATION_VERSION,
            pass_id=str(pass_id or ""),
        )

    ocr_run_id = store.start_run(
        page_uid=page_uid,
        source_file_sha256=source_sha256,
        engine=engine_id,
        engine_version=engine_version,
        manifest_id=manifest_id,
        model_sha256=model_sha256,
        analysis_run_id=run_id,
        generation_id=generation_id,
    )
    _register_planned_regions(
        store=store,
        ocr_run_id=ocr_run_id,
        entries=entries,
        page_uid=page_uid,
        source_sha256=source_sha256,
        generation_id=generation_id,
    )

    collected: list[OcrObservation] = []
    raster_candidates: list[dict] = []
    raster_summary: dict = {}
    page_inference_timeouts = 0
    timeouts_before = runtime.inference_timeouts_total
    inferences_before = runtime.inferences
    renders_before = runtime.renders
    rotations_before = runtime.rotations_attempted
    deskew_before = runtime.deskew_attempts
    blank_before = runtime.skipped_blank_regions
    inspected_before = runtime.inspected_regions
    dpis_before = len(runtime.render_dpis)
    try:
        page_index = int(source["page_index"])
        # CR6: once one title-block identity region has established the page's
        # read orientation with a well-formed two-turn consensus, a later prior
        # does not need the other-axis fallback. It still gets the full
        # page-oriented pair, so a competing identity in the other half is still
        # detected; only the redundant vertical turns are elided.
        page_identity_settled = False
        deferred_left = _deferred_left_priors(plan, config)

        def _entry_stream():
            yield from entries
            if deferred_left and _titleblock_labels_seen(collected, lookup) < TITLEBLOCK_LEFT_SKIP_LABELS:
                # Not registered up front: an opportunistic search is a coverage claim only
                # when it read text (see the persistence guard below).
                yield from deferred_left

        for entry_index, entry in enumerate(_entry_stream()):
            runtime.inference_timeout_this_region = False
            if cancel_check is not None and cancel_check():
                cancelled = True
                errors.append("OCR cancelled at a safe region boundary")
                break
            if page_deadline is not None and time.perf_counter() >= page_deadline:
                # The page budget is a hard wall-clock ceiling, checked only at
                # a safe region boundary. Completed regions stay persisted; the
                # remaining planned regions stay pending so a later pass can
                # resume them. The page must never be reported as fully read.
                timed_out = True
                remaining = max(0, len(entries) - entry_index)
                # EV-15B-8E F7: the stream also yields the deferred left-edge priors after the
                # planned entries, so a deadline there leaves no *planned* region uninspected.
                what = (
                    f"{remaining} planned region(s)"
                    if remaining
                    else "the left-edge title-block region(s)"
                )
                errors.append(
                    "local OCR page time budget "
                    f"({page_time_budget:.0f} s) exceeded; {what} "
                    "were not inspected, so coverage is partial"
                )
                break
            storage_key = storage_region_key(entry.region_key, generation_id)
            region_id = region_id_for(page_uid, storage_key)
            context = _region_cache_context(runtime, entry, page_uid, source_sha256)
            cached = _lookup_cached_region(runtime, context)
            error: str | None = None
            if cached is not None:
                # Warm path: reuse the completed OCR result without rendering.
                result, selected_rotation, selected_deskew = cached
                page_cache_hits += 1
                render_id = str(result.render_id)
                inspection_status = (
                    INSPECTION_TEXT if result.lines else INSPECTION_CONTENT_NO_TEXT
                )
                inspection_json = None
            else:
                try:
                    image, rendered = _render_planned_region(
                        doc=doc,
                        page_index=page_index,
                        page_uid=page_uid,
                        entry=entry,
                        config=config,
                    )
                except (RenderError, OcrIntegrationError) as exc:
                    errors.append(f"{entry.region_key}: render failed: {exc}")
                    store.mark_region(
                        region_id,
                        status=REGION_FAILED,
                        error=f"render failed: {exc}",
                        inspection_status=INSPECTION_OCR_FAILED,
                    )
                    continue
                runtime.renders += 1
                runtime.render_dpis.append(float(rendered.dpi))
                precheck = _region_precheck(image)
                classification = str(precheck.get("classification"))
                inspection_json = _inspection_json(precheck)
                if classification == "blank":
                    # Confidently blank: record the inspection, skip all OCR
                    # inference and all rotation/deskew attempts.
                    runtime.skipped_blank_regions += 1
                    runtime.inspected_regions += 1
                    store.upsert_region(
                        run_id=ocr_run_id,
                        page_uid=page_uid,
                        source_file_sha256=source_sha256,
                        region_key=storage_key,
                        role=entry.role,
                        clip=entry.bbox,
                        bbox=entry.bbox,
                        rotation=0,
                        deskew_degrees=0.0,
                        dpi=float(rendered.dpi),
                        preprocessing=entry.preprocessing,
                        preprocessing_version=entry.preprocessing_version,
                        render_id=str(rendered.image_sha256),
                        status=REGION_INSPECTED_NO_TEXT,
                        generation_id=generation_id,
                        inspection_status=INSPECTION_BLANK,
                        inspection_json=inspection_json,
                    )
                    continue
                runtime.inspected_regions += 1
                rotations_override: Sequence[int] | None = None
                # The opportunistic left-edge search (EV-15B-8F) never pays for deskew attempts.
                allow_deskew = entry not in deferred_left
                if classification in ("sparse", "linework") and entry.role != RegionRole.TITLE_BLOCK.value:
                    # Sparse/line-work tile: run one upright OCR pass first.
                    # Thin dimensions/callouts are still inspected by OCR, but
                    # the engine is not paid for four rotations and two deskews
                    # on an almost-empty body tile.
                    rotations_override = (0,)
                    allow_deskew = False
                result, error, selected_rotation, selected_deskew = _run_region_ocr(
                    runtime=runtime,
                    entry=entry,
                    image=image,
                    region_id=region_id,
                    source_sha256=source_sha256,
                    context=context,
                    lookup=lookup,
                    rotations_override=rotations_override,
                    allow_deskew=allow_deskew,
                    profile=profile,
                    page_rotation=rotation,
                    identity_orientation_settled=(
                        page_identity_settled
                        and entry.role == RegionRole.TITLE_BLOCK.value
                    ),
                )
                if (
                    rotations_override is not None
                    and (result is None or not result.lines)
                    and not runtime.inference_timeout_this_region
                ):
                    # Sparse pre-check bought the cheap upright attempt first.
                    # If it produced no text, fall back to the bounded rotation
                    # candidates so a rotated dimension/callout is not lost.
                    attempted_rotations = {
                        int(r) for r in (rotations_override or ())
                    }
                    # Keep every remaining candidate for a sparse/line-work
                    # tile. The cheap upright pass is only an optimisation; a
                    # genuinely rotated dimension/callout must still be found in
                    # either axis. Removing the redundant pass is safe, removing
                    # the other axis is not.
                    fallback_rotations = tuple(
                        int(r)
                        for r in entry.rotation_candidates
                        if int(r) not in attempted_rotations
                    )
                    if fallback_rotations:
                        fallback, fallback_error, fallback_rotation, fallback_deskew = (
                            _run_region_ocr(
                                runtime=runtime,
                                entry=entry,
                                image=image,
                                region_id=region_id,
                                source_sha256=source_sha256,
                                context=context,
                                lookup=lookup,
                                rotations_override=fallback_rotations,
                                allow_deskew=True,
                                profile=profile,
                                page_rotation=rotation,
                            )
                        )
                        if fallback is not None and fallback.lines:
                            result = fallback
                            error = fallback_error
                            selected_rotation = fallback_rotation
                            selected_deskew = fallback_deskew
                if runtime.inference_timeout_this_region and result is not None:
                    # The terminated attempt did not invalidate an earlier
                    # validated read; distinguish retention from a fully
                    # withheld region in the persisted run/coverage text.
                    errors.append(
                        f"{entry.region_key}: an OCR inference attempt timed out "
                        "after a validated read was retained"
                    )
                if (
                    cached is None
                    and entry.role == RegionRole.TITLE_BLOCK.value
                    and getattr(runtime, "last_identity_evidence", None)
                    and _identity_consensus_conclusive(runtime.last_identity_evidence)
                ):
                    page_identity_settled = True
                if result is None:
                    store.mark_region(
                        region_id,
                        status=REGION_FAILED,
                        error=error or "OCR failed",
                        inspection_status=INSPECTION_OCR_FAILED,
                        inspection_json=inspection_json,
                    )
                    errors.append(f"{entry.region_key}: {error or 'OCR failed'}")
                    continue
                inspection_status = (
                    INSPECTION_TEXT if result.lines else INSPECTION_CONTENT_NO_TEXT
                )
                render_id = str(result.render_id or rendered.image_sha256)
            if entry in deferred_left and not result.lines:
                # EV-15B-8F: a left-edge title-block search that read nothing leaves no region
                # row, so an optional search never turns a fully read page into a partial one.
                continue
            store.upsert_region(
                run_id=ocr_run_id,
                page_uid=page_uid,
                source_file_sha256=source_sha256,
                region_key=storage_key,
                role=entry.role,
                clip=entry.bbox,
                bbox=entry.bbox,
                rotation=selected_rotation,
                deskew_degrees=selected_deskew,
                dpi=float(entry.dpi),
                preprocessing=entry.preprocessing,
                preprocessing_version=entry.preprocessing_version,
                render_id=render_id,
                status=REGION_PENDING,
                generation_id=generation_id,
                inspection_status=inspection_status,
                inspection_json=inspection_json,
            )
            store.save_result(
                ocr_run_id,
                result,
                region_key=storage_key,
                role=entry.role,
                empty_status=REGION_NO_TEXT if not result.lines else REGION_UNREAD,
                inspection_status=inspection_status,
                inspection_json=inspection_json,
            )
            ocr_executed = True
            observations = observations_from_result(
                result,
                role=entry.role,
                region_key=storage_key,
                page_index=page_index,
            )
            collected.extend(observations)
            if error:
                errors.append(f"{entry.region_key}: {error}")
        # CONSTRUCTION REVIEW-27: the bounded advisory raster apparatus pass
        # runs while the verified source snapshot is still open. It is strictly
        # optional: a failure is recorded and never discards OCR evidence.
        if (
            doc is not None
            and collected
            and not cancelled
            and not timed_out
            and getattr(config, "raster_apparatus_enabled", False)
        ):
            try:
                from .raster_dimensions import detect_page_raster_apparatus

                raster_candidates, raster_summary = detect_page_raster_apparatus(
                    doc=doc,
                    page_index=page_index,
                    page_uid=page_uid,
                    observations=collected,
                    config=config,
                )
            except Exception as exc:  # noqa: BLE001 - optional evidence pass
                raster_candidates = []
                raster_summary = {
                    "version": "1.0.0",
                    "enabled": True,
                    "page_uid": page_uid,
                    "reason": f"detector_error:{exc.__class__.__name__}",
                    "errors": 1,
                }
    except (OcrIntegrationError, OSError) as exc:
        errors.append(str(exc))
    finally:
        if doc is not None:
            doc.close()

    # The bytes used for inference must still belong to the declared source
    # generation. If the file changed during rendering/inference, discard the
    # new OCR evidence rather than attributing it to the original hash.
    if source_path is not None and source_stat is not None:
        if _source_stat(source_path) != source_stat:
            source_changed = True
            errors.append(
                "source changed during OCR; OCR evidence for this page was rejected"
            )
            for region in store.get_regions(
                page_uid=page_uid, generation_id=generation_id
            ):
                if str(region["status"]) not in (REGION_FAILED,):
                    store.mark_region(
                        str(region["region_id"]),
                        status=REGION_FAILED,
                        error="source changed during OCR",
                    )
            collected = []
            raster_candidates = []
            raster_summary = {
                **raster_summary,
                "reason": "source_changed_during_ocr",
                "candidates": 0,
            }
            ocr_executed = False

    observations = tuple(collected)
    page_inferences = runtime.inferences - inferences_before
    page_inference_timeouts = (
        runtime.inference_timeouts_total - timeouts_before
    )
    completeness_reasons = list(errors)
    if page_inference_timeouts:
        completeness_reasons.append(
            f"{page_inference_timeouts} local OCR inference(s) exceeded the hard "
            "wall-clock budget and their isolated worker process was terminated; "
            "the affected attempt is withheld, a region is retained only when an "
            "earlier validated read exists, and the page is not fully reviewed"
        )
    if plan_truncated:
        completeness_reasons.append(
            "OCR plan was truncated by the resource limit; unprocessed page area "
            "must remain unread"
        )
    completeness = store.recompute_completeness(
        page_uid=page_uid,
        source_file_sha256=source_sha256,
        native_complete=native_complete,
        ocr_required=True,
        engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
        extra_reasons=tuple(completeness_reasons),
        analysis_run_id=run_id,
        generation_id=generation_id,
        identity_required=True,
        identity_status=IDENTITY_UNRESOLVED if source_changed else IDENTITY_NOT_EVALUATED,
        pass_id=pass_id,
    )
    if (
        plan_truncated or page_inference_timeouts
    ) and completeness.page_status == PAGE_FULLY_ANALYZED:
        # CR29: a terminated inference is a real coverage limitation even when a
        # different orientation/region produced a valid read. Never present a
        # page with a timed-out inference as fully reviewed.
        limitation = (
            "bound plan did not inspect every planned region; coverage is partial"
            if plan_truncated
            else (
                "a local OCR inference exceeded its hard wall-clock budget; "
                "coverage is partial"
            )
        )
        completeness = replace(
            completeness,
            page_status=PAGE_PARTIALLY_ANALYZED,
            ocr_complete=False,
            reasons=(
                *completeness.reasons,
                limitation,
            ),
        )
        store.record_completeness(
            completeness,
            analysis_run_id=run_id,
            generation_id=generation_id,
            pass_id=pass_id,
        )

    status_counts = store.region_status_counts(page_uid, generation_id=generation_id)
    pending_regions = int(status_counts.get(REGION_PENDING, 0)) + int(
        status_counts.get("running", 0)
    )
    if pending_regions:
        interrupted = True
        errors.append(
            f"{pending_regions} required OCR region(s) remain unprocessed; the page "
            "must not be marked indexed"
        )
    if source_changed:
        run_status = OCR_RUN_FAILED
    elif pending_regions or cancelled:
        run_status = OCR_RUN_INTERRUPTED
    elif errors and not observations:
        run_status = OCR_RUN_FAILED
    else:
        run_status = OCR_RUN_COMPLETED
    store.finish_run(
        ocr_run_id,
        status=run_status,
        error="; ".join(errors) if errors else None,
    )

    if observations:
        fusion_page_width, fusion_page_height = page_frame_size(source)
        fusion = fuse_native_and_ocr(
            native_spans,
            observations,
            profile=profile,
            page_width=fusion_page_width,
            page_height=fusion_page_height,
            collection_hints=collection_hints,
            native_runs=native_runs,
        )
        _record_ambiguity_hypotheses(store, fusion)
        runs = list(fusion.runs)
    else:
        runs = list(native_runs)

    # Identity is documentary authority. Only title-block-role OCR evidence
    # (plus native text) may establish or compete for the printed drawing
    # identity. Body-tile OCR remains engineering evidence and can never
    # promote a filename, a stray page label or a tile-local number into the
    # authoritative identity. The one bounded exception (EV-15B-7, indexing.py
    # `body_tile_fallback`) re-runs identity over all OCR text only when this
    # title-block-role reading gave no qualified identity, under the same
    # authority policy, and accepts only a block with several distinct field labels.
    identity_runs = list(native_runs)
    identity_observations = tuple(
        observation
        for observation in observations
        if str(getattr(observation, "role", "")) == RegionRole.TITLE_BLOCK.value
    )
    if identity_observations:
        identity_fusion = _fuse_identity_observations(
            native_spans,
            identity_observations,
            profile=profile,
            page_width=fusion_page_width,
            page_height=fusion_page_height,
            collection_hints=collection_hints,
            native_runs=native_runs,
        )
        identity_runs = list(identity_fusion.runs)

    inference_worker: dict[str, Any] = {}
    worker_metrics = getattr(runtime.engine, "worker_metrics", None)
    if callable(worker_metrics):
        try:
            inference_worker = dict(worker_metrics())
        except Exception as exc:  # evidence only; never break the page outcome
            inference_worker = {"error": f"{exc.__class__.__name__}: {exc}"}
    if own_runtime:
        runtime.close()

    page_dpis = runtime.render_dpis[dpis_before:]
    return PageOcrOutcome(
        page_uid=page_uid,
        runs=runs,
        observations=observations,
        completeness=completeness,
        plan=plan,
        fusion=fusion,
        executed=ocr_executed,
        cancelled=cancelled,
        interrupted=interrupted,
        timed_out=timed_out,
        truncated=plan_truncated,
        inference_timeouts=page_inference_timeouts,
        inference_worker=inference_worker,
        cache_hits=page_cache_hits,
        inferences=page_inferences,
        errors=tuple(errors),
        duration_ms=(time.perf_counter() - started) * 1000.0,
        reference_duplicates=reference_duplicates,
        generation_id=generation_id,
        pass_id=str(pass_id or ""),
        integration_version=OCR_INTEGRATION_VERSION,
        skipped_blank_regions=runtime.skipped_blank_regions - blank_before,
        inspected_regions=runtime.inspected_regions - inspected_before,
        rotations_attempted=runtime.rotations_attempted - rotations_before,
        deskew_attempts=runtime.deskew_attempts - deskew_before,
        renders=runtime.renders - renders_before,
        render_dpi_min=round(min(page_dpis), 3) if page_dpis else None,
        render_dpi_max=round(max(page_dpis), 3) if page_dpis else None,
        identity_runs=identity_runs,
        raster_apparatus=tuple(raster_candidates),
        raster_apparatus_summary=dict(raster_summary),
    )


__all__ = [
    "OCR_INTEGRATION_VERSION",
    "OcrIntegrationError",
    "OcrRuntime",
    "PageOcrOutcome",
    "build_ocr_runtime",
    "coverage_summary",
    "identity_status_for",
    "integrate_page_ocr",
    "record_page_interpretation",
]
