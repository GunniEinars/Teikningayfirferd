"""Phase 4 visual-analysis controller.

Orchestrates the two mandatory capabilities:

* **Independent visual discovery** (Pass A): render each page/region, ask the
  configured visual model to describe the drawing and surface *new* possible
  inconsistencies, and persist the observations.
* **Targeted verification** (Pass B): re-examine the Phase 3 candidates and the
  cross-drawing relationships against the rendered evidence, without overwriting
  the deterministic findings.

All state lives in SQLite, so a pass can be interrupted and resumed by a fresh
process. Rendering and validation are offline; a live model is only contacted
when the provider is configured *and* explicitly authorized, and never beyond
the configured budget.
"""

from __future__ import annotations

import json
import threading
import time
import traceback
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from .config import Config
from .constants import (
    ASSESS_UNABLE,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    CMP_ROLE_SOURCE,
    CMP_ROLE_TARGET,
    CMP_UNABLE,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPAT_COMPATIBLE,
    COVERAGE_FAILED,
    COVERAGE_FULL,
    COVERAGE_INCOMPLETE,
    COVERAGE_NOT_COVERED,
    COVERAGE_PARTIAL,
    DCMP_ERROR,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DIM_BASIS_NATIVE_SPECIFICATION,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_NOT_CROSS_CHECKED,
    DISAGREE_UNSUPPORTED,
    OBS_EVIDENCE_VERIFIED,
    OBS_EVIDENCE_LOCALIZED,
    OBS_POTENTIAL_INCONSISTENCY,
    PROMPT_VERSION,
    REGION_REQUIRED,
    REGION_RESOLVED,
    REGION_UNREADABLE,
    REGION_UNSUPPORTED,
    SCHEMA_VERSION,
    VALID_INCOMPLETE,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VIS_PHASE_COMPARE,
    VIS_PHASE_DISCOVERY,
    VIS_PHASE_FULL,
    VIS_PHASE_VERIFY,
    VIS_STATUS_BLOCKED,
    VIS_STATUS_COMPLETED,
    VIS_STATUS_COMPLETED_WITH_FAILURES,
    VIS_STATUS_FAILED,
    VIS_STATUS_INTERRUPTED,
    VIS_STATUS_PAUSED,
    VIS_STATUS_PLANNED,
    VIS_STATUS_RUNNING,
    VIS_STATUS_STOPPED,
    VISUAL_RULE_VERSION,
    VISUAL_RUN_TERMINAL,
    VISUAL_SCHEMA_VERSION,
    VISUAL_TASK_KINDS,
    VTASK_CANDIDATE_VERIFY,
    VTASK_COMPLETED,
    VTASK_CROSS_COMPARE,
    VTASK_FAILED,
    VTASK_OBSERVATION_EXTRACT,
    VTASK_PAGE_OVERVIEW,
    VTASK_PENDING,
    VTASK_REGION_DISCOVERY,
    VTASK_RUNNING,
    VTASK_SKIPPED,
    VTASK_TILE,
    VRESP_RATE_LIMITED,
)
from .findings_store import FindingsStore
from .index_store import IndexStore, stable_hash
from .profiles import identifier_parts, norm_identifier
from .storage import Database, utcnow
from .vision import (
    ImageInput,
    VisionConfig,
    VisionRequest,
    VisionResponse,
    VisualModelProvider,
    NullVisionProvider,
    build_provider,
    destination_is_local,
    host_is_loopback,
    resolve_max_output_tokens,
)
from .visual_discovery import (
    CATEGORY_MAP,
    build_candidate,
    build_phase3_dedupe_index,
    marker_target_conflict_categories,
    page_marker_target_map,
    qualify_potential,
    repeated_marker_conflict_refuted,
)
from .visual_planning import (
    PlanEstimate,
    PlannedTask,
    VisualBudget,
    VisualPlanner,
    budget_exceeded,
    budget_has_limits,
    estimate_plan,
)
from .visual_rendering import (
    RenderError,
    open_document,
    open_page_frame,
    persist_render,
    render_around_anchor,
    render_page,
    render_region,
)
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    OBSERVATION_SYSTEM,
    SchemaError,
    ValidationContext,
    VERIFICATION_SYSTEM,
    comparison_user_prompt,
    consolidate_fragmented_observations,
    discovery_user_prompt,
    extract_json_detailed,
    observation_extraction_user_prompt,
    salvage_truncated_objects,
    validate_comparison,
    validate_discovery,
    validate_observation_extraction,
    validate_verification,
    verification_user_prompt,
)
from .visual_store import VisualStore, page_file_index
from .visual_comparison import (
    COMPARISON_RULE_VERSION,
    ComparisonResult,
    StructuredObservation,
    assess_compatibility,
    build_completeness,
    compare_observations,
    completeness_identity_established,
    cross_check_verdict,
    derive_comparison_state,
    evidence_level_for,
    incomparable_semantics_result,
    resolve_comparison_type,
    strip_element_from_measurement,
    unit_datum_compatibility_established,
)

_RESPONSE_TEXT_LIMIT = 20000  # raw model text persisted per response (untrusted data)

# Hard cap on provider calls for a single task execution. The persisted
# per-task ``max_attempts`` (planning default 2) is the normal budget; this cap
# guarantees a pathological stored value can never make one execution unbounded.
_MAX_PROVIDER_ATTEMPTS_PER_TASK = 3

# Validation statuses that mean "do not trust this as an identifier and queue a
# deeper crop". Reused for findings-materialisation exclusion, quarantine-region
# recording and follow-up planning.
_LOW_TRUST_STATUSES = (VALID_QUARANTINED, VALID_OVERVIEW_ONLY_SMALL_TEXT)

# Hard upper bound on worker threads. A stored/CLI concurrency above this is
# clamped, so no caller can spawn a runaway number of workers. The benchmark
# qualifies 1/2/4/8; this leaves generous headroom while staying bounded.
_MAX_CONCURRENCY = 32

# Suffix of the per-run control file written by the shell to request a
# cooperative Pause. It lives in the engine data directory (never in the
# analysis database), so it survives a process/OS restart, is readable by a
# fresh process, and needs no schema migration.
_ANALYSIS_CONTROL_SUFFIX = ".visual.control.json"


class AnalysisControl:
    """Durable cooperative control channel for a visual run.

    The requested action is a small JSON document
    ``{"action": "pause", "requested_at": ...}`` written to a per-run file in the
    engine data directory. The running engine polls it and, on ``pause``, stops
    dispatching new tasks and settles in-flight work. The file is deliberately
    *not* stored in the database: the shell can write it while the engine holds
    the DB, it survives restarts, and it cannot alter the persisted analysis
    schema or rows. ``clear()`` removes the request (called on resume).
    """

    def __init__(self, path: str | Path | None):
        self.path = Path(path) if path else None

    @classmethod
    def for_run(cls, data_dir: str | Path, run_id: str) -> "AnalysisControl":
        # Fail closed on an unsafe run id: the control file is derived from
        # caller data (registry or an imported engine DB) and must never escape
        # the engine data directory via path separators or `..`.
        if (
            not run_id
            or run_id in (".", "..")
            or any(c in run_id for c in ("/", "\\", "\x00"))
        ):
            raise ValueError(f"unsafe run id for analysis control file: {run_id!r}")
        base = Path(data_dir)
        path = base / f"{run_id}{_ANALYSIS_CONTROL_SUFFIX}"
        try:
            base_resolved = base.resolve()
            if base_resolved not in path.resolve().parents:
                raise ValueError(
                    f"analysis control path escapes the engine data dir: {path}"
                )
        except OSError:  # pragma: no cover - resolution best effort
            pass
        return cls(path)

    def requested_action(self) -> str | None:
        if self.path is None:
            return None
        try:
            if not self.path.exists():
                return None
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        action = data.get("action") if isinstance(data, dict) else None
        return action if action in ("pause", "stop") else None

    def clear(self) -> None:
        if self.path is None:
            return
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:  # pragma: no cover - best effort; a stale request is safe
            pass


class _RateLimitGate:
    """Process-wide, thread-safe 429 brake shared by every concurrent worker.

    When any worker observes a rate limit, all workers briefly slow down before
    their next provider call. This bounds the cost of a provider-imposed rate
    limit without serialising healthy calls, and complements the per-request
    bounded retry/backoff the provider already performs.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._until = 0.0
        self.rate_limited = 0

    def wait(self) -> None:
        while True:
            with self._lock:
                delay = self._until - time.monotonic()
            if delay <= 0:
                return
            time.sleep(min(delay, 1.0))

    def note(self, response) -> None:
        status = getattr(response, "http_status", None)
        transport = getattr(response, "transport_status", None)
        if status == 429 or transport == VRESP_RATE_LIMITED:
            retry_after = getattr(response, "retry_after_s", None)
            try:
                cooldown = float(retry_after) if retry_after else 2.0
            except (TypeError, ValueError):
                cooldown = 2.0
            cooldown = min(60.0, max(1.0, cooldown))
            with self._lock:
                self._until = max(self._until, time.monotonic() + cooldown)
                self.rate_limited += 1


class VisualRunNotFoundError(Exception):
    pass


class VisualRunBlockedError(Exception):
    pass


class NotVisualizableError(Exception):
    pass


class VisualRunIncompatibleError(Exception):
    """Raised when a resume target no longer matches the run it belongs to.

    Resuming a visual pass must reuse *the same* source manifest and the same
    analysis configuration it was planned under. If the source manifest, the
    index digest or the prompt/schema/rule versions differ, folding the old
    persisted tasks into the new analysis would mix unrelated results, so resume
    is refused and the caller is told to start a new analysis instead.
    """


def new_visual_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"vis-{stamp}-{uuid.uuid4().hex[:8]}"


def derive_run_status(counts: dict, *, budget_hit: bool = False) -> str:
    """Honest run status from persisted task counts.

    A run may only report ``completed`` when every planned task finished without
    failure or a budget skip. ``VTASK_SKIPPED`` means planned work was never
    attempted (for example after a resume following a budget cut), so it must be
    surfaced as ``completed_with_failures`` rather than a plain engineering
    review.
    """
    remaining = counts.get(VTASK_PENDING, 0)
    running = counts.get(VTASK_RUNNING, 0)
    failed = counts.get(VTASK_FAILED, 0)
    skipped = counts.get(VTASK_SKIPPED, 0)
    # A task still `running` (an interrupted or stranded worker) is unfinished
    # work: a run must never report `completed` while one remains.
    if remaining or running:
        return VIS_STATUS_RUNNING
    if failed or skipped or budget_hit:
        return VIS_STATUS_COMPLETED_WITH_FAILURES
    return VIS_STATUS_COMPLETED


def active_worker_count(running: int, max_concurrency) -> int:
    """The number of visual tasks genuinely executing right now.

    The persisted ``running`` task count is a *claim* count, not an execution
    count: the concurrent dispatcher deliberately keeps a bounded prefetch
    window of up to ``2 x max_concurrency`` tasks claimed (marked ``running``)
    so the worker threads never idle waiting on the dispatcher, which means the
    raw count can legitimately exceed the configured worker count. The tasks
    that are actually executing are bounded by the thread-pool size — and that
    is what the UI's "workers" gauge means. Report that bound, never an inflated
    claim count.

    When the configured concurrency is unknown (older budget data), fall back to
    the raw count instead of inventing a bound.
    """
    try:
        workers = int(max_concurrency)
    except (TypeError, ValueError):
        return int(running)
    if workers < 1:
        return int(running)
    return min(int(running), workers)


def summarise_comparison_stages(
    *,
    relationships_present: int,
    pairs_resolved: int,
    pairs_fully_located: int,
    planned: int,
    completed: int,
    failed: int,
    skipped: int,
    pending: int,
    coverage_incomplete: bool,
) -> dict:
    """Honest stage accounting for cross-drawing comparison work.

    Distinguishes a genuine *absence* of comparable relationships from an
    unresolved relationship graph, from planned work that has not finished, and
    from a fully completed pass. A run with zero comparison pairs must never imply
    that all relevant drawings were successfully cross-compared; the actual
    reason is recorded in ``state``.
    """
    if relationships_present == 0:
        state = "no_relationships"
    elif pairs_resolved == 0:
        state = "unresolved_relationships"
    elif planned == 0:
        state = "relationships_not_planned"
    elif pending > 0:
        state = "planned_in_progress"
    elif failed or skipped:
        state = "completed_with_failures"
    elif coverage_incomplete:
        state = "completed_coverage_incomplete"
    else:
        state = "completed_successfully"
    return {
        "relationships_present": relationships_present,
        "pairs_resolved": pairs_resolved,
        "pairs_fully_located": pairs_fully_located,
        "planned": planned,
        "completed": completed,
        "failed": failed,
        "skipped": skipped,
        "pending": pending,
        "coverage_incomplete": coverage_incomplete,
        "state": state,
        # The honest inverse of "all planned comparison work completed": a run
        # with nothing planned can never set this true.
        "all_planned_comparison_completed": state == "completed_successfully",
    }


@dataclass
class VisualOutcome:
    visual_run_id: str
    run_id: str
    phase: str
    status: str
    provider: str | None = None
    model: str | None = None
    is_live: bool = False
    authorized: bool = False
    blocked_reason: str | None = None
    dry_run: bool = False
    tasks_total: int = 0
    tasks_run: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    tasks_skipped: int = 0
    tasks_pending: int = 0
    observations: int = 0
    potential_inconsistencies: int = 0
    symbols: int = 0
    verifications: int = 0
    comparisons: int = 0
    new_findings: int = 0
    coverage: dict = field(default_factory=dict)
    comparison_summary: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)
    estimate: dict | None = None
    duration_s: float = 0.0
    complete: bool = False

    def to_dict(self) -> dict:
        return {
            "visual_run_id": self.visual_run_id,
            "run_id": self.run_id,
            "phase": self.phase,
            "status": self.status,
            "provider": self.provider,
            "model": self.model,
            "is_live": self.is_live,
            "authorized": self.authorized,
            "blocked_reason": self.blocked_reason,
            "dry_run": self.dry_run,
            "tasks": {
                "total": self.tasks_total,
                "run": self.tasks_run,
                "completed": self.tasks_completed,
                "failed": self.tasks_failed,
                "skipped": self.tasks_skipped,
                "pending": self.tasks_pending,
            },
            "observations": self.observations,
            "potential_inconsistencies": self.potential_inconsistencies,
            "symbols": self.symbols,
            "verifications": self.verifications,
            "comparisons": self.comparisons,
            "new_findings": self.new_findings,
            "coverage": self.coverage,
            "comparison_summary": self.comparison_summary,
            "usage": self.usage,
            "estimate": self.estimate,
            "duration_s": self.duration_s,
            "complete": self.complete,
        }


class VisualController:
    def __init__(
        self,
        db: Database,
        config: Config,
        vision_config: VisionConfig | None = None,
        provider: VisualModelProvider | None = None,
    ):
        self.db = db
        self.config = config
        self.vision_config = vision_config or VisionConfig()
        self.provider = provider or build_provider(self.vision_config)
        self.store = VisualStore(db)
        self.index_store = IndexStore(db)
        self.findings_store = FindingsStore(db)
        self.planner = VisualPlanner(db)
        # (abs_path, sha256, size, mtime_ns) tuples already verified this session;
        # avoids re-hashing the same source file for every tile of a page while
        # still detecting an in-place change (size/mtime participate in the key).
        self._verified_sources: set[tuple] = set()
        # Concurrency plumbing. A single provider instance is shared by every
        # worker (it is thread-safe after the per-request refactor); each worker
        # thread gets its own SQLite connection via a thread-local controller.
        self._db_path = Path(getattr(db, "db_path", "")) if getattr(db, "db_path", None) else None
        self._gate = _RateLimitGate()
        # Serialises the render-row existence-check + insert so two workers can
        # never create duplicate `visual_renders` rows for the same content (and
        # therefore a stable render-id/request-fingerprint across workers).
        self._render_lock = threading.Lock()
        # Per-request-fingerprint reservation: only one worker may be inside the
        # probe -> provider call -> persist lifecycle for a given fingerprint at
        # a time. A second worker with an identical fingerprint blocks, then
        # re-probes and reuses the persisted response instead of issuing a
        # duplicate billable call. Distinct fingerprints never contend.
        self._fp_registry_lock = threading.Lock()
        self._fp_locks: dict[str, threading.Lock] = {}
        # The fingerprint lock currently held by *this* controller's worker thread
        # (released by ``_execute_claimed`` in its ``finally``).
        self._held_fingerprint: threading.Lock | None = None
        self._worker_local = threading.local()
        self._worker_controllers: list[VisualController] = []
        self._worker_lock = threading.Lock()

    # ------------------------------------------------------------------
    # Concurrent-worker database isolation
    # ------------------------------------------------------------------
    def _worker_controller(self) -> "VisualController":
        """Return this thread's controller, bound to its own DB connection.

        SQLite connections cannot be shared across threads, so each worker
        thread lazily opens its own connection (WAL + busy_timeout) and its own
        store objects. The provider and the rate-limit gate are shared.
        """
        ctrl = getattr(self._worker_local, "ctrl", None)
        if ctrl is not None:
            return ctrl
        if self._db_path is None:  # pragma: no cover - defensive
            raise VisualRunBlockedError("cannot open a worker connection without a db path")
        from .storage import Database as _Database

        wdb = _Database(self._db_path, check_same_thread=False)
        ctrl = VisualController(
            wdb, self.config, vision_config=self.vision_config, provider=self.provider
        )
        ctrl._gate = self._gate
        ctrl._render_lock = self._render_lock
        ctrl._fp_registry_lock = self._fp_registry_lock
        ctrl._fp_locks = self._fp_locks
        # Share the source-hash memo across workers so the same PDF is not
        # re-hashed once per worker (the set is only ever add/membership).
        ctrl._verified_sources = self._verified_sources
        with self._worker_lock:
            self._worker_controllers.append(ctrl)
        self._worker_local.ctrl = ctrl
        return ctrl

    def _close_worker_controllers(self) -> None:
        with self._worker_lock:
            controllers = list(self._worker_controllers)
            self._worker_controllers.clear()
        for ctrl in controllers:
            try:
                ctrl.db.close()
            except Exception:  # pragma: no cover - best effort
                pass

    def _fingerprint_guard(self, request_fingerprint: str) -> threading.Lock:
        """Return the (process-shared) lock for one request fingerprint."""
        with self._fp_registry_lock:
            lock = self._fp_locks.get(request_fingerprint)
            if lock is None:
                lock = threading.Lock()
                self._fp_locks[request_fingerprint] = lock
            return lock

    def _release_held_fingerprint(self) -> None:
        """Release the fingerprint reservation held by this worker thread."""
        lock = self._held_fingerprint
        self._held_fingerprint = None
        if lock is not None:
            try:
                lock.release()
            except RuntimeError:  # pragma: no cover - released already
                pass

    # ------------------------------------------------------------------
    # Run identity / source access
    # ------------------------------------------------------------------
    def _page_meta(self, run_id: str) -> dict[str, dict]:
        return page_file_index(
            self.db, run_id,
            columns=("rp.page_uid", "rp.page_index", "rf.rel_path", "rf.sha256",
                     "rf.run_file_id", "p.width_pt", "p.height_pt"),
        )

    def _source_path(self, run, meta: dict) -> Path:
        return Path(run["source_root"]) / Path(meta["rel_path"])

    def _verify_source_unchanged(self, meta: dict, abs_path: Path) -> None:
        if not abs_path.exists():
            raise NotVisualizableError(f"source file disappeared: {meta['rel_path']}")
        # Adaptive tiling renders many regions per page; cache the verified
        # digest for the lifetime of this controller so the same source file is
        # read/hashed once, not once per tile. The cache key includes size and
        # mtime so an in-place change invalidates it and is still detected.
        st = abs_path.stat()
        cache_key = (str(abs_path), meta.get("sha256"), st.st_size, st.st_mtime_ns)
        if cache_key in self._verified_sources:
            return
        import hashlib

        h = hashlib.sha256()
        with open(abs_path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != meta["sha256"]:
            raise NotVisualizableError(
                f"source file changed since discovery: {meta['rel_path']}"
            )
        self._verified_sources.add(cache_key)

    # ------------------------------------------------------------------
    # Planning
    # ------------------------------------------------------------------
    def plan(
        self,
        run_id: str,
        *,
        phase: str = VIS_PHASE_DISCOVERY,
        budget: VisualBudget | None = None,
        limit_pages: int | None = None,
        limit_tasks: int | None = None,
        detection_id: str | None = None,
        finding_ids: list[int] | None = None,
        notes: str | None = None,
        skills_enabled: bool = False,
    ) -> tuple[str, list[PlannedTask], PlanEstimate]:
        run = self.db.get_run(run_id)
        if run is None:
            raise VisualRunNotFoundError(run_id)
        if not self.index_store.iter_identities(run_id):
            raise NotVisualizableError(
                f"Run {run_id} has no Phase 2 index; run 'index' before visual planning."
            )
        budget = budget or VisualBudget()
        tasks: list[PlannedTask] = []
        if phase in (VIS_PHASE_DISCOVERY, VIS_PHASE_FULL):
            tasks.extend(
                self.planner.plan_discovery(
                    run_id, limit_pages=limit_pages,
                    max_pixels=self.vision_config.max_pixels,
                    dpi=self.vision_config.dpi,
                    adaptive=self.vision_config.adaptive_tiling,
                )
            )
        if phase in (VIS_PHASE_VERIFY, VIS_PHASE_FULL):
            tasks.extend(
                self.planner.plan_candidate_verification(run_id, finding_ids=finding_ids)
            )
        if phase in (VIS_PHASE_COMPARE, VIS_PHASE_FULL):
            # Resolve each pair's evidence once and share it across both planners
            # (deterministic ordering and task identity are preserved).
            pairs = self.planner.resolved_pairs(run_id)
            # Per-side structured-observation extraction runs first so each side
            # is persisted independently before the deterministic comparison.
            tasks.extend(self.planner.plan_comparison_extractions(run_id, pairs=pairs))
            tasks.extend(self.planner.plan_cross_comparisons(run_id, pairs=pairs))
            if skills_enabled:
                # Phase 8 routing: a skill-bound model extraction is scheduled only
                # for pages the dimension skill selected where the drawing's own
                # native text does not already resolve comparable dimensions. A
                # routing failure must never abort planning, so it degrades to "no
                # extra skill tasks".
                try:
                    need_pages = self._skill_model_fallback_pages(run_id)
                except Exception as exc:  # noqa: BLE001
                    self.db.add_event(
                        run_id, "visual_skill_routing_failed",
                        f"skill routing failed: {exc.__class__.__name__}: {exc}",
                    )
                    need_pages = set()
                if need_pages:
                    tasks.extend(
                        self.planner.plan_skill_extractions(
                            run_id, pairs=pairs, need_pages=need_pages
                        )
                    )
        # De-duplicate within the plan (discovery tiles share a page, etc.).
        seen: set[str] = set()
        unique: list[PlannedTask] = []
        for t in tasks:
            if t.dedupe_key in seen:
                continue
            seen.add(t.dedupe_key)
            unique.append(t)
        if limit_tasks is not None:
            unique = unique[:limit_tasks]

        caps = self.provider.capabilities()
        price_in = caps.pricing_input_per_1k
        price_out = caps.pricing_output_per_1k
        estimate = estimate_plan(
            unique, dpi=self.vision_config.dpi, price_in=price_in,
            price_out=price_out, currency=caps.currency,
            max_image_tokens=caps.max_image_tokens,
        )

        visual_run_id = new_visual_run_id()
        meta = self.index_store.get_index_meta(run_id)
        config_snapshot = self._config_snapshot()
        self.store.create_visual_run(
            visual_run_id=visual_run_id,
            run_id=run_id,
            phase=phase,
            provider=self.provider.kind,
            model=self.provider.model,
            model_version=self.provider.model_version,
            prompt_version=PROMPT_VERSION,
            response_schema_version=VISUAL_SCHEMA_VERSION,
            visual_rule_version=VISUAL_RULE_VERSION,
            engine_version=self.config.engine_version,
            schema_version=SCHEMA_VERSION,
            visual_config=config_snapshot,
            manifest_fingerprint=run["source_root_hash"],
            index_digest=meta["digest"] if meta else None,
            detection_id=detection_id,
            authorized=self._is_authorized(),
            is_live=self.provider.is_live,
            budget=budget.to_dict(),
            status=VIS_STATUS_PLANNED,
            notes=notes,
            skills_enabled=skills_enabled,
        )
        self.store.snapshot_model_config(
            visual_run_id,
            config_snapshot,
            caps.to_dict(),
        )
        self.store.enqueue_tasks(visual_run_id, run_id, unique)
        return visual_run_id, unique, estimate

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def _is_authorized(self) -> bool:
        return bool(self.vision_config.authorized) or not self.provider.requires_authorization

    def _can_transmit_collection(self) -> bool:
        """Cloud transmission requires explicit collection-specific consent.

        A genuinely local/offline endpoint never transmits, so no consent is
        needed. Locality is decided by the *effective destination*, not by the
        provider kind: a live provider (including ``ollama``) pointed at a
        non-loopback ``base_url`` is treated as cloud and must have
        ``collection_authorized``. A provider can therefore never bypass
        collection consent merely by claiming to be local.
        """
        if not self.provider.is_live:
            return True
        if destination_is_local(
            self.provider.kind, getattr(self.provider, "base_url", None)
        ):
            return True
        return bool(self.vision_config.collection_authorized)

    def _pending_estimate(self, visual_run_id: str) -> dict:
        """Estimate the remaining spend for a run (including resume)."""
        rows = self.store.pending_tasks(visual_run_id, include_failed=True)
        tasks = [
            PlannedTask(
                task_kind=r["task_kind"], page_uid=r["page_uid"],
                target_page_uid=r["target_page_uid"], finding_id=r["finding_id"],
                relationship_edge_id=r["relationship_edge_id"],
                region=_loads(r["region_json"]),
                target_region=(_loads(r["context_json"]) or {}).get("target_region"),
                context=_loads(r["context_json"]) or {},
            )
            for r in rows
        ]
        caps = self.provider.capabilities()
        return estimate_plan(
            tasks, dpi=self.vision_config.dpi,
            price_in=caps.pricing_input_per_1k, price_out=caps.pricing_output_per_1k,
            currency=caps.currency,
        ).to_dict()

    def _config_snapshot(self) -> dict:
        snapshot = {
            **self.vision_config.provenance(),
            "prompt_version": PROMPT_VERSION,
            "response_schema_version": VISUAL_SCHEMA_VERSION,
        }
        pricing_fn = getattr(self.provider, "pricing_snapshot", None)
        pricing = pricing_fn() if callable(pricing_fn) else None
        if pricing:
            snapshot["provider_pricing"] = pricing
        prov_fn = getattr(self.provider, "provenance", None)
        provider_provenance = prov_fn() if callable(prov_fn) else None
        if provider_provenance:
            snapshot["provider_provenance"] = provider_provenance
        return snapshot

    def _resume_incompatibilities(
        self, vrun, run, phase: str | None
    ) -> list[str]:
        """Return the concrete reasons a persisted visual run cannot be resumed.

        Empty means the run still matches the current source manifest and the
        analysis configuration, so its persisted observations/assessments/
        findings/evidence can be safely reused. The run's own ``phase`` is
        always authoritative; a caller-requested phase that differs is a
        mismatch.
        """
        problems: list[str] = []
        if phase is not None and vrun["phase"] != phase:
            problems.append(f"phase '{vrun['phase']}' != requested '{phase}'")
        # Source manifest identity: the run must describe the same source bytes.
        if run["source_root_hash"] and vrun["manifest_fingerprint"] != run["source_root_hash"]:
            problems.append("source manifest fingerprint changed")
        # Index digest: the persisted tasks were planned from a specific index.
        meta = self.index_store.get_index_meta(run["run_id"])
        if meta is not None and vrun["index_digest"] and meta["digest"] != vrun["index_digest"]:
            problems.append("index digest changed")
        # Analysis configuration identity: prompts/schema/rules must be the same.
        if vrun["prompt_version"] != PROMPT_VERSION:
            problems.append(
                f"prompt version '{vrun['prompt_version']}' != '{PROMPT_VERSION}'"
            )
        if vrun["response_schema_version"] != VISUAL_SCHEMA_VERSION:
            problems.append(
                f"response schema version '{vrun['response_schema_version']}' "
                f"!= '{VISUAL_SCHEMA_VERSION}'"
            )
        if vrun["visual_rule_version"] != VISUAL_RULE_VERSION:
            problems.append(
                f"visual rule version '{vrun['visual_rule_version']}' "
                f"!= '{VISUAL_RULE_VERSION}'"
            )
        # Provider/model identity: only compare when both sides name one, so a
        # resume with an unspecified provider is not spuriously refused.
        prev_kind = vrun["provider"]
        cur_kind = getattr(self.provider, "kind", None)
        if prev_kind and cur_kind and prev_kind != cur_kind:
            problems.append(f"provider '{prev_kind}' != '{cur_kind}'")
        elif prev_kind and cur_kind and prev_kind == cur_kind:
            prev_model = vrun["model"]
            cur_model = getattr(self.provider, "model", None)
            if prev_model and cur_model and prev_model != cur_model:
                problems.append(f"model '{prev_model}' != '{cur_model}'")
        return problems

    def _assert_resume_compatible(self, vrun, run, phase: str | None) -> None:
        problems = self._resume_incompatibilities(vrun, run, phase)
        if problems:
            raise VisualRunIncompatibleError(
                f"visual run {vrun['visual_run_id']} cannot be resumed: "
                + "; ".join(problems)
                + ". Start a new analysis instead of resuming."
            )

    def run(
        self,
        run_id: str,
        *,
        visual_run_id: str | None = None,
        phase: str | None = None,
        budget: VisualBudget | None = None,
        limit: int | None = None,
        detection_id: str | None = None,
        finding_ids: list[int] | None = None,
        resume: bool = False,
        notes: str | None = None,
        dry_run: bool = False,
        allow_unbounded: bool = False,
        control: "AnalysisControl | None" = None,
        skills_enabled: bool | None = None,
    ) -> VisualOutcome:
        started = time.perf_counter()
        run = self.db.get_run(run_id)
        if run is None:
            raise VisualRunNotFoundError(run_id)

        planned_est = None
        if visual_run_id:
            vrun = self.store.get_visual_run(visual_run_id)
            if vrun is None or vrun["run_id"] != run_id:
                raise VisualRunNotFoundError(visual_run_id)
            # An explicit run id is still a *resume* when the caller says so:
            # never continue a persisted run whose manifest/config no longer
            # matches the current analysis.
            if resume:
                self._assert_resume_compatible(vrun, run, phase)
        elif resume:
            vrun = self.store.latest_visual_run(run_id, phase)
            if vrun is None:
                raise VisualRunNotFoundError(f"no visual run to resume for {run_id}")
            # Reject/repair an incompatible historical run rather than silently
            # reusing it merely because it is the latest database entry.
            self._assert_resume_compatible(vrun, run, phase)
            visual_run_id = vrun["visual_run_id"]
        else:
            visual_run_id, _tasks, planned_est = self.plan(
                run_id, phase=phase or VIS_PHASE_DISCOVERY, budget=budget,
                detection_id=detection_id, finding_ids=finding_ids, notes=notes,
                skills_enabled=bool(skills_enabled),
            )
            vrun = self.store.get_visual_run(visual_run_id)

        assert vrun is not None
        visual_run_id = vrun["visual_run_id"]
        phase = vrun["phase"]
        # Phase 8: the *stored* run decides whether the Engineering Skills stage
        # runs. A run created without it (and every historical/stopped run) keeps
        # skills disabled and is never retroactively reprocessed by a newer skill
        # version on resume.
        skills_enabled = bool(vrun["skills_enabled"])
        budget = budget or VisualBudget.from_dict(
            _loads(vrun["budget_json"]) if vrun["budget_json"] else None
        )

        outcome = VisualOutcome(
            visual_run_id=visual_run_id, run_id=run_id, phase=phase,
            status=VIS_STATUS_RUNNING, provider=vrun["provider"], model=vrun["model"],
            is_live=bool(vrun["is_live"]), authorized=bool(vrun["authorized"]),
            dry_run=dry_run,
        )
        # Surface the planned spend so a live run is never dispatched without the
        # caller being able to see (and the budget gate being able to bound) it.
        outcome.estimate = (
            planned_est.to_dict() if planned_est is not None
            else self._pending_estimate(visual_run_id)
        )

        # Authorization gate: a live provider must be explicitly authorized.
        if self.provider.is_live and not self._is_authorized():
            reason = (
                "Visual model calls are not authorized. Set vision_config.authorized "
                "or pass --authorize (and provide credentials) before running live."
            )
            self.store.set_visual_run_status(visual_run_id, VIS_STATUS_BLOCKED, completed=False)
            outcome.status = VIS_STATUS_BLOCKED
            outcome.blocked_reason = reason
            outcome.duration_s = round(time.perf_counter() - started, 3)
            return outcome

        if dry_run and self.provider.is_live:
            raise VisualRunBlockedError(
                "dry-run must not call a live provider; configure a non-live provider"
            )

        # Confidentiality gate: a live cloud provider additionally requires
        # collection-specific consent before any rendered drawing is transmitted.
        if not self._can_transmit_collection():
            reason = (
                "Uploading drawings to a cloud provider requires collection-specific "
                "authorization. Set vision_config.collection_authorized or pass "
                "--authorize-collection (and confirm you are authorized to transmit "
                "this source collection) before running live."
            )
            self.store.set_visual_run_status(visual_run_id, VIS_STATUS_BLOCKED, completed=False)
            outcome.status = VIS_STATUS_BLOCKED
            outcome.blocked_reason = reason
            outcome.duration_s = round(time.perf_counter() - started, 3)
            return outcome

        # Spend gate: a live (paid) provider must not start an unbounded run.
        # An explicit budget limit (tasks/images/tokens/cost) is required unless
        # the caller records an explicit unbounded-spend decision.
        if self.provider.is_live and not dry_run and not allow_unbounded and not budget_has_limits(budget):
            reason = (
                "A live visual analysis requires an explicit budget limit "
                "(--max-cost and/or --max-tasks, or the equivalent config). "
                "Refusing to start an unbounded paid run; pass --allow-unbounded "
                "only after an explicit spend decision."
            )
            self.store.set_visual_run_status(visual_run_id, VIS_STATUS_BLOCKED, completed=False)
            outcome.status = VIS_STATUS_BLOCKED
            outcome.blocked_reason = reason
            outcome.duration_s = round(time.perf_counter() - started, 3)
            return outcome

        # A pause requested before any dispatch (or carried over from a previous
        # session and not yet cleared) is honoured immediately *only when work
        # remains*: a pause that arrives after the plan is already complete must
        # never mislabel a finished run as `paused` or skip finalisation.
        if control is not None and control.requested_action() == "pause":
            if self.store.task_counts(visual_run_id).get(VTASK_PENDING, 0) > 0:
                return self._paused_outcome(outcome, visual_run_id, run_id, started, control)
            control.clear()

        reverted = self.store.reset_running_tasks(visual_run_id)
        if reverted:
            interrupted = self.store.interrupted_task_ids(visual_run_id)
            # An interrupted in-flight request may have completed (and been
            # charged) remotely even though no response was persisted locally.
            # Revert it to a recoverable state and record an audit trail; it is
            # re-attempted only within the current authorization and budget gates.
            self.db.add_event(
                run_id,
                "visual_recovery",
                f"reverted {reverted} interrupted visual task(s) with no durable "
                f"response; recoverable task ids: {interrupted}",
            )

        self.store.set_visual_run_status(visual_run_id, VIS_STATUS_RUNNING)
        try:
            page_meta = self._page_meta(run_id)
            known_ids = self._known_identifiers(run_id)

            # Clamp to a bounded ceiling so a pathological stored/CLI value can never
            # spawn a runaway number of worker threads.
            concurrency = max(1, min(int(getattr(budget, "max_concurrency", 1) or 1), _MAX_CONCURRENCY))
            try:
                if concurrency <= 1:
                    tasks_run, budget_hit, paused = self._run_serial(
                        visual_run_id, vrun, run, page_meta, known_ids,
                        dry_run=dry_run, budget=budget, limit=limit, control=control,
                    )
                else:
                    tasks_run, budget_hit, paused = self._run_concurrent(
                        visual_run_id, vrun, run, page_meta, known_ids,
                        dry_run=dry_run, budget=budget, limit=limit, control=control,
                        concurrency=concurrency,
                    )
            finally:
                self._close_worker_controllers()

            # A pause only means "stop with work remaining". If the plan is already
            # complete (a late request), the run finishes normally and the request is
            # consumed so it cannot fire on the next (follow-up/resume) run.
            if paused and self.store.task_counts(visual_run_id).get(VTASK_PENDING, 0) > 0:
                return self._paused_outcome(outcome, visual_run_id, run_id, started, control)
            if control is not None:
                control.clear()

            # Materialize new findings from persisted potential observations.
            new_findings = self._materialize_discovery(
                run_id, visual_run_id, vrun, skills_enabled=bool(skills_enabled)
            )
            # Phase 8: deterministic Engineering Skills stage. Runs only when this run
            # was created with skills enabled; adds candidates never removes findings.
            skill_summary = {"enabled": bool(skills_enabled)}
            if skills_enabled:
                try:
                    skill_summary = self._run_engineering_skills(run_id, visual_run_id, vrun)
                except Exception as exc:  # noqa: BLE001 - a skill failure must not fail the run
                    self.db.add_event(
                        run_id, "visual_skill_stage_failed",
                        f"engineering skills stage failed: {exc.__class__.__name__}: {exc}",
                    )
                    skill_summary = {"enabled": True, "error": str(exc)[:500]}
            self._update_coverage(run_id, visual_run_id, page_meta, phase)

            counts = self.store.task_counts(visual_run_id)
            remaining = counts.get(VTASK_PENDING, 0)
            running_after = counts.get(VTASK_RUNNING, 0)
            failed = counts.get(VTASK_FAILED, 0)
            status = derive_run_status(counts, budget_hit=budget_hit)
            # Never stamp ``completed_at`` while any task is still pending *or*
            # running: the completion stamp must agree with ``status`` (which treats a
            # running task as unfinished), or a run could be persisted as
            # ``running`` with a non-NULL ``completed_at``.
            self.store.set_visual_run_status(
                visual_run_id, status, completed=(remaining == 0 and running_after == 0)
            )

            outcome.status = status
            outcome.tasks_total = sum(counts.values())
            outcome.tasks_completed = counts.get(VTASK_COMPLETED, 0)
            outcome.tasks_failed = failed
            outcome.tasks_skipped = counts.get(VTASK_SKIPPED, 0)
            outcome.tasks_pending = remaining
            outcome.tasks_run = tasks_run
            obs_counts = self.store.observation_counts(visual_run_id)
            outcome.observations = sum(
                v for k, v in obs_counts.items() if k != OBS_POTENTIAL_INCONSISTENCY
            )
            outcome.potential_inconsistencies = obs_counts.get(OBS_POTENTIAL_INCONSISTENCY, 0)
            outcome.verifications = len(self.store.list_assessments(run_id, visual_run_id))
            outcome.comparisons = int(
                self.db.conn.execute(
                    "SELECT COUNT(*) n FROM visual_comparisons WHERE visual_run_id = ?",
                    (visual_run_id,),
                ).fetchone()["n"]
            )
            outcome.new_findings = new_findings
            outcome.usage = self.store.usage_totals(visual_run_id)
            outcome.coverage = self.store.coverage_counts(visual_run_id)
            outcome.comparison_summary = self.comparison_summary(run_id, visual_run_id)
            outcome.complete = remaining == 0
            outcome.duration_s = round(time.perf_counter() - started, 3)
            return outcome
        except BaseException as exc:  # noqa: BLE001 - persist before propagating
            # A visual failure must never remain durably `running`. The task-level
            # failures are already isolated; only an unexpected control/materialisation
            # failure reaches here. Record a terminal failed state and the real error,
            # then let the caller receive the original exception (truthful failure).
            self._mark_visual_run_failed(visual_run_id, run_id, exc)
            raise

    def _task_over_budget(self, visual_run_id: str, task_row, budget) -> list[str]:
        """Budget reasons this single task would breach (empty = allowed)."""
        # ``task_row`` has already been claimed (status 'running') in the
        # concurrent path, so subtract it from the running count: the candidate
        # estimate below already accounts for this task. In the serial path the
        # row is still pending, so running is 0 and this is a no-op.
        running = self.store.task_counts(visual_run_id).get(VTASK_RUNNING, 0)
        spent = self._spent(visual_run_id, extra_tasks=max(0, running - 1))
        caps = self.provider.capabilities()
        single = estimate_plan(
            [self._task_from_row(task_row)],
            dpi=self.vision_config.dpi,
            price_in=caps.pricing_input_per_1k,
            price_out=caps.pricing_output_per_1k,
            currency=caps.currency,
            max_image_tokens=caps.max_image_tokens,
        )
        return budget_exceeded(single, spent, budget)

    def _run_serial(
        self, visual_run_id, vrun, run, page_meta, known_ids, *,
        dry_run, budget, limit, control,
    ) -> tuple[int, bool, bool]:
        """The original single-threaded loop, with a cooperative pause check.

        Kept byte-for-byte equivalent to the previous sequential behaviour for
        ``max_concurrency = 1`` (the deterministic baseline), including the
        snapshot of pending tasks taken before the loop.
        """
        pending = self.store.pending_tasks(visual_run_id, task_kinds=None)
        tasks_run = 0
        budget_hit = False
        for task_row in pending:
            if control is not None and control.requested_action() == "pause":
                return tasks_run, budget_hit, True
            if limit is not None and tasks_run >= limit:
                break
            over = self._task_over_budget(visual_run_id, task_row, budget)
            if over:
                budget_hit = True
                self.store.skip_task(int(task_row["task_id"]), "budget: " + "; ".join(over))
                continue
            tasks_run += 1
            self._process_task(
                task_row, vrun, run, page_meta, known_ids, dry_run=dry_run, budget=budget
            )
        return tasks_run, budget_hit, False

    def _run_concurrent(
        self, visual_run_id, vrun, run, page_meta, known_ids, *,
        dry_run, budget, limit, control, concurrency,
    ) -> tuple[int, bool, bool]:
        """Bounded, dependency-safe concurrent dispatch.

        Tasks are processed one **priority band** at a time (lowest number
        first). This preserves the serial loop's ordering guarantees — an
        extraction (priority 20) always completes before the ``cross_compare``
        that consumes it (priority 26) — while running every independent task
        inside a band concurrently. Claiming is atomic across worker
        connections, so no task runs twice; the in-flight window is bounded to
        ``2 x concurrency`` so no unbounded queue can form. A cooperative pause
        stops dispatch, drains the in-flight tasks, and returns ``paused=True``.
        """
        tasks_run = 0
        budget_hit = False
        paused = False
        max_workers = max(1, int(concurrency))
        inflight_cap = max_workers * 2

        def _pause_requested() -> bool:
            return control is not None and control.requested_action() == "pause"

        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="vworker") as pool:
            while True:
                if _pause_requested():
                    paused = True
                    break
                wave = self.store.next_pending_priority(visual_run_id)
                if wave is None:
                    break
                inflight: dict = {}
                limit_reached = False
                while True:
                    # Reap completed futures first so the in-flight window count
                    # is exact: a finished future must never be counted as both
                    # terminal (via task_counts) and still in flight.
                    for _done in [f for f in inflight if f.done()]:
                        inflight.pop(_done, None)
                    if _pause_requested():
                        paused = True
                        break
                    if limit is not None and tasks_run >= limit:
                        limit_reached = True
                        break
                    if len(inflight) >= inflight_cap:
                        done, _ = wait(set(inflight), return_when=FIRST_COMPLETED)
                        for fut in done:
                            inflight.pop(fut, None)
                        continue
                    task_row = self.store.claim_next_pending(visual_run_id, priority=wave)
                    if task_row is None:
                        break
                    over = self._task_over_budget(visual_run_id, task_row, budget)
                    if over:
                        budget_hit = True
                        self.store.skip_task(
                            int(task_row["task_id"]), "budget: " + "; ".join(over)
                        )
                        continue
                    tasks_run += 1
                    fut = pool.submit(
                        self._worker_execute, task_row, vrun, run, page_meta,
                        known_ids, dry_run, budget,
                    )
                    inflight[fut] = task_row
                # Barrier: finish the whole priority band before the next one, so
                # no task can start before the lower-priority inputs it needs.
                if inflight:
                    wait(set(inflight))
                if paused or limit_reached:
                    break
                if limit is not None and tasks_run >= limit:
                    break
        return tasks_run, budget_hit, paused

    def _worker_execute(
        self, task_row, vrun, run, page_meta, known_ids, dry_run, budget
    ) -> None:
        """Run one already-claimed task on the calling worker thread.

        Uses this thread's own controller (and therefore its own SQLite
        connection); never raises — a task failure is recorded durably exactly
        as in the serial path.
        """
        task_id = int(task_row["task_id"])
        attempt = int(task_row["attempts"])
        worker = None
        try:
            worker = self._worker_controller()
            worker._execute_claimed(
                task_row, vrun, run, page_meta, known_ids,
                dry_run=dry_run, budget=budget, attempt=attempt,
            )
        except BaseException as exc:  # noqa: BLE001 - never leave a claimed task stranded
            # ``_execute_claimed`` handles every Exception itself, but a
            # BaseException (e.g. an interrupt during a worker) or a failed
            # worker-connection open would otherwise leave the claimed task
            # `running` forever. Fail it durably on a connection owned by *this*
            # thread (the main connection must not be used cross-thread).
            self._fail_claimed_task(worker, task_id, vrun, attempt, exc)

    def _fail_claimed_task(self, worker, task_id, vrun, attempt, exc) -> None:
        """Durably mark a claimed task failed from within a worker thread."""
        db = worker.db if worker is not None else None
        store = worker.store if worker is not None else None
        own_db = False
        try:
            if store is None:
                if self._db_path is None:
                    return
                from .storage import Database as _Database

                db = _Database(self._db_path, check_same_thread=False)
                store = self.store.__class__(db)
                own_db = True
            store.fail_task(task_id, f"{exc.__class__.__name__}: {exc}")
            store.record_task_error(
                vrun["visual_run_id"], task_id, attempt,
                exc.__class__.__name__, str(exc),
            )
            db.add_error(
                vrun["run_id"], "visual", f"visual_{exc.__class__.__name__}",
                str(exc) or exc.__class__.__name__,
                traceback_text=traceback.format_exc(limit=5),
            )
        except BaseException:  # pragma: no cover - best effort; recovery will requeue
            pass
        finally:
            if own_db and db is not None:
                try:
                    db.close()
                except Exception:  # pragma: no cover
                    pass

    def _paused_outcome(self, outcome, visual_run_id, run_id, started, control) -> VisualOutcome:
        """Persist and report an honest, resumable ``paused`` state."""
        counts = self.store.task_counts(visual_run_id)
        self.store.set_visual_run_status(visual_run_id, VIS_STATUS_PAUSED)
        self.db.add_event(
            run_id,
            "visual_paused",
            "analysis paused; in-flight work settled, completed work preserved, "
            "remaining tasks stay pending and resumable",
        )
        if control is not None:
            # Consume the request: the persisted ``paused`` status is now the
            # source of truth, so a later Resume is not immediately re-paused by
            # a stale request file.
            control.clear()
        outcome.status = VIS_STATUS_PAUSED
        outcome.tasks_total = sum(counts.values())
        outcome.tasks_completed = counts.get(VTASK_COMPLETED, 0)
        outcome.tasks_failed = counts.get(VTASK_FAILED, 0)
        outcome.tasks_skipped = counts.get(VTASK_SKIPPED, 0)
        outcome.tasks_pending = counts.get(VTASK_PENDING, 0)
        outcome.usage = self.store.usage_totals(visual_run_id)
        outcome.coverage = self.store.coverage_counts(visual_run_id)
        outcome.comparison_summary = self.comparison_summary(run_id, visual_run_id)
        outcome.complete = outcome.tasks_pending == 0
        outcome.duration_s = round(time.perf_counter() - started, 3)
        return outcome

    def _mark_visual_run_failed(self, visual_run_id: str, run_id: str, exc: BaseException) -> None:
        """Persist a terminal ``failed`` state for an unexpected visual failure.

        Called from the top-level run guard before the exception is re-raised, so
        a process that survives the failure (for example the bridge) can never
        leave the run durably ``running``. The original exception stays
        authoritative; this is best-effort durable bookkeeping only.
        """
        reason = f"{type(exc).__name__}: {exc}"
        try:
            self.store.set_visual_run_status(
                visual_run_id, VIS_STATUS_FAILED, completed=False
            )
        except Exception:  # pragma: no cover - best effort
            pass
        try:
            self.db.add_error(
                run_id, "visual", "visual_run_failed", reason,
                traceback_text=traceback.format_exc(limit=8),
            )
        except Exception:  # pragma: no cover - best effort
            pass
        try:
            self.db.add_event(
                run_id, "visual_run_failed",
                f"visual run {visual_run_id} failed: {reason}",
            )
        except Exception:  # pragma: no cover - best effort
            pass

    def recover_interrupted(
        self,
        run_id: str,
        visual_run_id: str | None = None,
        *,
        reason: str = "interrupted",
    ) -> dict:
        """Mark interrupted in-flight tasks recoverable without executing work.

        Used after a process is stopped/killed: tasks left ``running`` are
        reverted to ``pending`` (they carry no durable response), the effective
        run status is re-derived from persisted counts, and the recovery is
        recorded in the audit trail. No model call is made here, so this is safe
        to invoke on a stop; any re-attempt happens later behind the normal
        authorization and budget gates.

        ``reason`` distinguishes an operator Stop (``"stopped"``) from an
        unexpected process disappearance (``"interrupted"``). Both are durable,
        non-success outcomes; when pending work remains they are persisted as
        such instead of the old misleading ``running`` state. A run that has no
        unfinished task is still re-derived normally (completed/failed), so a
        late recovery cannot relabel finished work.
        """
        run = self.db.get_run(run_id)
        if run is None:
            raise VisualRunNotFoundError(run_id)
        vrun = (
            self.store.get_visual_run(visual_run_id)
            if visual_run_id
            else self.store.latest_visual_run(run_id)
        )
        if vrun is None:
            return {"run_id": run_id, "visual_run_id": None, "recovered": 0}
        vrid = vrun["visual_run_id"]
        reverted = self.store.reset_running_tasks(vrid)
        if reverted:
            self.db.add_event(
                run_id,
                "visual_recovery",
                f"reverted {reverted} interrupted visual task(s) on stop; "
                "no durable response was persisted, tasks are recoverable",
            )
        counts = self.store.task_counts(vrid)
        # A durable paused run must stay paused (resumable) — recovery of an
        # interrupted in-flight task must never silently downgrade it to
        # `running`, which would misreport a user-requested pause as an active
        # analysis.
        pending = counts.get(VTASK_PENDING, 0)
        if vrun["status"] == VIS_STATUS_PAUSED and pending > 0:
            status = VIS_STATUS_PAUSED
        elif pending > 0:
            status = (
                VIS_STATUS_STOPPED if reason == "stopped" else VIS_STATUS_INTERRUPTED
            )
        else:
            status = derive_run_status(counts)
        # Only call a run completed when no planned task remains.
        self.store.set_visual_run_status(
            vrid, status, completed=pending == 0
        )
        self.db.add_event(
            run_id,
            "visual_stopped" if reason == "stopped" else "visual_interrupted",
            f"visual run {vrid} recovered after "
            + ("an operator stop" if reason == "stopped" else "unexpected termination")
            + f"; status={status}, pending={pending}, reverted={reverted}",
        )
        return {
            "run_id": run_id,
            "visual_run_id": vrid,
            "recovered": reverted,
            "status": status,
            "reason": reason,
            "task_states": counts,
            "interrupted_tasks": self.store.interrupted_task_ids(vrid),
        }

    def _task_from_row(self, row) -> PlannedTask:
        context = _loads(row["context_json"]) or {}
        t = PlannedTask(
            task_kind=row["task_kind"], page_uid=row["page_uid"],
            target_page_uid=row["target_page_uid"], finding_id=row["finding_id"],
            relationship_edge_id=row["relationship_edge_id"],
            region=_loads(row["region_json"]),
            target_region=context.get("target_region"),
            context=context,
            dedupe_key=row["dedupe_key"],
            skill_id=(row["skill_id"] if "skill_id" in row.keys() else None),
            skill_version=(row["skill_version"] if "skill_version" in row.keys() else None),
        )
        return t

    def _process_task(
        self, task_row, vrun, run, page_meta: dict, known_ids: set[str], *,
        dry_run: bool, budget=None,
    ) -> None:
        task_id = int(task_row["task_id"])
        attempt = int(task_row["attempts"]) + 1
        self.store.claim_task(task_id)
        self._execute_claimed(
            task_row, vrun, run, page_meta, known_ids,
            dry_run=dry_run, budget=budget, attempt=attempt,
        )

    def _execute_claimed(
        self, task_row, vrun, run, page_meta: dict, known_ids: set[str], *,
        dry_run: bool, budget=None, attempt: int,
    ) -> None:
        """Execute an already-claimed task and durably mark its outcome.

        Shared by the serial (``claim_task``) and concurrent
        (``claim_next_pending``) paths; ``attempt`` is the 1-based attempt number
        for this execution. Never raises: any failure is recorded against the
        task and in the run's error log, exactly as before.
        """
        task_id = int(task_row["task_id"])
        try:
            self._execute_task(
                task_row, vrun, run, page_meta, known_ids,
                dry_run=dry_run, budget=budget, attempt=attempt,
            )
            self.store.complete_task(task_id)
        except Exception as exc:
            self.store.fail_task(task_id, f"{exc.__class__.__name__}: {exc}")
            self.store.record_task_error(
                vrun["visual_run_id"], task_id, attempt, exc.__class__.__name__, str(exc)
            )
            self.db.add_error(
                vrun["run_id"], "visual", f"visual_{exc.__class__.__name__}",
                str(exc) or exc.__class__.__name__,
                page_uid=task_row["page_uid"], traceback_text=traceback.format_exc(limit=5),
            )
        finally:
            # Always free the fingerprint reservation, on success, failure and
            # early return, so an identical request is never permanently blocked.
            self._release_held_fingerprint()

    # -- one task -----------------------------------------------------------
    def _execute_task(
        self, task_row, vrun, run, page_meta, known_ids, *, dry_run: bool, budget=None,
        attempt: int | None = None,
    ) -> None:
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        task = self._task_from_row(task_row)
        task_id = int(task_row["task_id"])

        rendered = self._render_for_task(task, run, page_meta)
        if not rendered:
            raise NotVisualizableError("no render produced for task")

        # Persist renders (content-addressed) and collect image inputs.
        images: list[ImageInput] = []
        render_ids: list[int] = []
        for image in rendered:
            path = persist_render(image, self.config.visual_dir, visual_run_id)
            # Reuse an identical render within this run so the request fingerprint
            # (and therefore duplicate-call protection) stays stable across
            # retries AND across concurrent workers. The check+insert is
            # serialised by a shared lock: without it two workers rendering the
            # same image could create duplicate rows and divergent render ids,
            # defeating duplicate-call protection for identical evidence.
            with self._render_lock:
                existing = self.db.conn.execute(
                    "SELECT render_id FROM visual_renders WHERE visual_run_id = ? "
                    "AND image_sha256 = ? AND render_kind = ? ORDER BY render_id LIMIT 1",
                    (visual_run_id, image.image_sha256, image.render_kind),
                ).fetchone()
                render_id = (
                    int(existing["render_id"]) if existing is not None
                    else self.store.record_render(visual_run_id, task_id, image, path)
                )
            render_ids.append(render_id)
            images.append(
                ImageInput(
                    media_type="image/png", data=image.image_bytes,
                    label=image.render_kind, page_uid=image.page_uid,
                    render_id=render_id, approximate=image.approximate,
                    detail=self.vision_config.image_detail,
                )
            )

        request = self._build_request(task, images, page_meta)
        # Duplicate-call protection: reuse a *successfully parsed and stored*
        # identical response. The probe requires ``parsed_ok = 1``, not merely an
        # HTTP-OK row: an attempt that returned a malformed body also has
        # ``ok = 1`` (the transport succeeded) but produced no validated reading,
        # so treating it as reusable would complete a task with zero
        # observations. Only a row this run finished persisting is reused.
        # Reserve this request fingerprint for the *entire* probe -> provider
        # call -> persist lifecycle, not merely the initial lookup: a concurrent
        # worker with an identical fingerprint blocks here and, once released,
        # re-probes and reuses the durable response instead of issuing a
        # duplicate billable request. The reservation is released by
        # ``_execute_claimed`` in its ``finally``. Distinct fingerprints never
        # contend. The probe is re-checked *after* acquiring so a worker that was
        # waiting reuses the response the winner just persisted.
        guard = self._fingerprint_guard(request.request_fingerprint)
        guard.acquire()
        self._held_fingerprint = guard
        prior = self.db.conn.execute(
            "SELECT 1 FROM visual_model_responses WHERE visual_run_id = ? AND request_fingerprint = ? "
            "AND ok = 1 AND parsed_ok = 1 LIMIT 1",
            (visual_run_id, request.request_fingerprint),
        ).fetchone()
        if prior is not None:
            return

        if dry_run:
            # Offline dry run: renders + request wiring validated, no model call.
            return
        if not self.vision_config.can_call:
            # Null provider (or an unauthorized one): render only, never call.
            return

        if attempt is None:
            attempt = int(task_row["attempts"]) + 1
        page_uid = task.page_uid
        meta = page_meta.get(page_uid, {})
        source_identifier = self._drawing_id(run_id, page_uid)
        ctx = ValidationContext(
            page_uid=page_uid or "",
            known_identifiers=known_ids,
            allowed_identifiers=self._allowed_identifiers(run_id, page_uid),
            render=rendered[0] if rendered else None,
            source_text=self._page_source_text(page_uid),
            manifest_identifiers=known_ids,
            render_kind=rendered[0].render_kind if rendered else None,
        )

        # Bounded *technical* retry for a non-empty provider response that is not
        # parseable as JSON (the observed ``Extra data`` failure class). The budget
        # is finite per task execution (the persisted ``max_attempts``, hard
        # capped), re-validates every attempt from scratch, persists each raw
        # response and a non-silent audit event, and never silently accepts a
        # malformed engineering observation: if no attempt parses, the task still
        # fails honestly. Transport failures are already retried inside the
        # provider; truncation is deliberately not retried (the same request and
        # output budget would truncate again) and is salvaged and reported
        # incomplete, exactly as before.
        attempts_budget = _provider_attempts_for_task(task_row)
        obj = None
        json_method = None
        provider_attempt = 0
        while True:
            provider_attempt += 1
            # Shared 429 brake: if any concurrent worker was rate-limited, all
            # workers wait briefly before their next call (the provider still
            # performs its own bounded per-request retry/backoff too).
            self._gate.wait()
            response = self.provider.analyze(request)
            self._gate.note(response)
            usage_payload = _usage_with_attempts(response)
            response_id = self.store.record_model_response(
                visual_run_id, task_id, attempt,
                request.request_fingerprint, response.provider, response.model,
                response.http_status, response.ok, response.transport_status,
                (response.text or "")[:_RESPONSE_TEXT_LIMIT], False, None,
                usage_payload, response.latency_ms,
            )
            if response.usage and (
                response.usage.input_tokens is not None
                or response.usage.output_tokens is not None
                or response.usage.cost_estimate is not None
            ):
                self.store.record_usage(
                    visual_run_id, task_id, response.provider, response.model,
                    usage_payload,
                    response.usage.cost_estimate
                    or _compute_cost(response.usage, self.provider.capabilities()),
                    response.usage.currency or self.provider.capabilities().currency,
                )
            if not response.ok:
                raise NotVisualizableError(
                    f"provider did not return a usable response: {response.transport_status}: {response.error}"
                )

            # A truncated response is explicitly *incomplete*: it is never parsed
            # as a finished analysis and never counts as successful visual
            # coverage. The task is marked failed so it is reported as incomplete.
            # Fully formed observations before the truncation point are salvaged
            # (bounded) so completed work is not thrown away.
            if response.truncated:
                salvaged = self._salvage_truncated_response(
                    vrun, task, task_id, response, ctx, source_identifier,
                    request.request_fingerprint,
                )
                raise NotVisualizableError(
                    "provider output truncated (finish_reason=length) at max_output_tokens="
                    f"{request.max_output_tokens}; task marked incomplete"
                    + (f"; salvaged {salvaged} complete observation(s)" if salvaged else "")
                )

            try:
                obj, json_method = extract_json_detailed(response.text)
            except SchemaError as exc:
                # Record the unsuccessful parse on the SAME row (raw_response is
                # preserved untouched; parsed_ok stays 0; the validation error is
                # attached) rather than inserting a second row. One response =
                # one row, so row counts never double-count a provider call.
                self.store.mark_model_response_parsed(response_id, False, [str(exc)])
                if provider_attempt < attempts_budget:
                    # Respect an explicit caller ceiling: re-check the remaining
                    # allowance before spending on another attempt. With no
                    # explicit ceiling this is empty (retries always allowed).
                    limited = self._retry_budget_exceeded(
                        visual_run_id, task_row, budget
                    )
                    if limited:
                        self.db.add_event(
                            run_id,
                            "visual_format_retry_budget_limited",
                            f"task {task_id} ({task.task_kind}): not retrying after a "
                            "non-JSON response because the explicit budget would be "
                            f"exceeded: {'; '.join(limited)}; "
                            f"cause: {exc.__class__.__name__}: {exc}",
                        )
                        raise
                    self.db.add_event(
                        run_id,
                        "visual_format_retry",
                        f"task {task_id} ({task.task_kind}): provider response did "
                        f"not parse as JSON (attempt {provider_attempt}/{attempts_budget}); "
                        "retrying the same request within the bounded technical "
                        f"retry budget; cause: {exc.__class__.__name__}: {exc}",
                    )
                    continue
                raise
            break

        if json_method == "recovered":
            # Non-silent provenance: the model's single reading was malformed only
            # by a spurious extra top-level closing brace; the full object was
            # recovered and is validated exactly like a well-formed response.
            self.db.add_event(
                run_id,
                "visual_json_recovered",
                f"task {task_id} ({task.task_kind}): recovered one JSON object "
                "whose only defect was a spurious extra top-level closing brace; "
                "the complete model reading was validated normally",
            )

        if task.task_kind in (VTASK_PAGE_OVERVIEW, VTASK_TILE, VTASK_REGION_DISCOVERY):
            self._store_discovery(
                vrun, task, task_id, obj, ctx, rendered[0], source_identifier,
                request.request_fingerprint,
            )
        elif task.task_kind == VTASK_OBSERVATION_EXTRACT:
            self._store_observation_extraction(
                vrun, task, task_id, obj, ctx, rendered, source_identifier,
                request.request_fingerprint,
            )
        elif task.task_kind == VTASK_CANDIDATE_VERIFY:
            self._store_verification(
                vrun, task, obj, both_sides_available=len(rendered) > 1,
                render=rendered[0], request=request, response=response,
            )
        elif task.task_kind == VTASK_CROSS_COMPARE:
            self._store_comparison(
                vrun, task, obj, both_sides_available=len(rendered) > 1,
                response=response, request=request,
            )

        # Persist the successful-parsing status only AFTER the validated reading
        # has been stored. ``parsed_ok = 1`` therefore means "parsed *and*
        # consumed", so the duplicate-call probe above can never reuse a response
        # whose observations/assessments were not durably persisted.
        self.store.mark_model_response_parsed(response_id, True)

    # -- rendering ----------------------------------------------------------
    def _render_for_task(self, task: PlannedTask, run, page_meta):
        from .visual_rendering import render_around_anchor, render_page, render_region

        rendered = []
        if task.page_uid is None:
            return rendered
        if task.task_kind == VTASK_CANDIDATE_VERIFY:
            region = task.region or {}
            if region.get("anchor_x") is not None:
                rendered.append(
                    self._render_anchor(
                        run, page_meta, task.page_uid,
                        float(region["anchor_x"]), float(region["anchor_y"]),
                        task.task_kind,
                    )
                )
            else:
                rendered.append(self._render_full(run, page_meta, task.page_uid, task.task_kind))
            if task.target_page_uid and task.context.get("target_available"):
                rendered.append(
                    self._render_full(run, page_meta, task.target_page_uid, task.task_kind)
                )
        elif task.task_kind == VTASK_OBSERVATION_EXTRACT:
            # One side of a comparison: a targeted high-resolution crop where a
            # reliable anchor exists, otherwise whole-page context (never a
            # guessed crop). The render kind records which regime was used.
            region = task.region or {}
            if region.get("anchor_x") is not None:
                rendered.append(
                    self._render_anchor(
                        run, page_meta, task.page_uid,
                        float(region["anchor_x"]), float(region["anchor_y"]),
                        VTASK_OBSERVATION_EXTRACT,
                    )
                )
            else:
                rendered.append(
                    self._render_full(run, page_meta, task.page_uid, VTASK_PAGE_OVERVIEW)
                )
        elif task.task_kind == VTASK_CROSS_COMPARE:
            # Whole-page context for both sides PLUS a high-resolution crop of
            # each located region. Two under-resolved full pages are never the
            # only evidence for a small measurement or label.
            rendered.append(self._render_full(run, page_meta, task.page_uid, VTASK_PAGE_OVERVIEW))
            src_region = task.region or {}
            if src_region.get("anchor_x") is not None:
                rendered.append(
                    self._render_anchor(
                        run, page_meta, task.page_uid,
                        float(src_region["anchor_x"]), float(src_region["anchor_y"]),
                        VTASK_CROSS_COMPARE,
                    )
                )
            if task.target_page_uid:
                rendered.append(
                    self._render_full(run, page_meta, task.target_page_uid, VTASK_PAGE_OVERVIEW)
                )
                tgt_region = task.target_region or {}
                if tgt_region.get("anchor_x") is not None:
                    rendered.append(
                        self._render_anchor(
                            run, page_meta, task.target_page_uid,
                            float(tgt_region["anchor_x"]), float(tgt_region["anchor_y"]),
                            VTASK_CROSS_COMPARE,
                        )
                    )
        else:
            rect = (task.region or {}).get("pdf_rect")
            anchor = (task.region or {}).get("anchor_x")
            if rect:
                rendered.append(self._render_rect(run, page_meta, task.page_uid, rect, task.task_kind))
            elif anchor is not None:
                rendered.append(
                    self._render_anchor(
                        run, page_meta, task.page_uid,
                        float(anchor), float((task.region or {}).get("anchor_y")),
                        task.task_kind,
                    )
                )
            else:
                rendered.append(self._render_full(run, page_meta, task.page_uid, task.task_kind))
        return rendered

    def _open_source(self, run, meta: dict):
        abs_path = self._source_path(run, meta)
        self._verify_source_unchanged(meta, abs_path)
        doc = open_document(abs_path)
        return doc

    def _render_full(self, run, page_meta, page_uid, kind):
        meta = page_meta.get(page_uid)
        if meta is None:
            raise NotVisualizableError(f"page not in run: {page_uid}")
        doc = self._open_source(run, meta)
        try:
            return render_page(
                doc, int(meta["page_index"]), page_uid, dpi=self.vision_config.dpi,
                render_kind=kind, max_pixels=self.vision_config.max_pixels,
            )
        finally:
            doc.close()

    def _render_rect(self, run, page_meta, page_uid, rect, kind):
        meta = page_meta.get(page_uid)
        if meta is None:
            raise NotVisualizableError(f"page not in run: {page_uid}")
        doc = self._open_source(run, meta)
        try:
            return render_region(
                doc, int(meta["page_index"]), page_uid, tuple(rect),
                dpi=self.vision_config.dpi, render_kind=kind,
                max_pixels=self.vision_config.max_pixels,
            )
        finally:
            doc.close()

    def _render_anchor(self, run, page_meta, page_uid, cx, cy, kind):
        meta = page_meta.get(page_uid)
        if meta is None:
            raise NotVisualizableError(f"page not in run: {page_uid}")
        doc = self._open_source(run, meta)
        try:
            return render_around_anchor(
                doc, int(meta["page_index"]), page_uid, cx, cy,
                context_pt=self.vision_config.context_pt, dpi=self.vision_config.dpi,
                render_kind=kind, max_pixels=self.vision_config.max_pixels,
            )
        finally:
            doc.close()

    # -- request building ---------------------------------------------------
    def _build_request(self, task: PlannedTask, images, page_meta) -> VisionRequest:
        if task.task_kind in (VTASK_PAGE_OVERVIEW, VTASK_TILE, VTASK_REGION_DISCOVERY):
            system = DISCOVERY_SYSTEM
            context = self._discovery_context(task)
            user = discovery_user_prompt(context)
        elif task.task_kind == VTASK_OBSERVATION_EXTRACT:
            system = OBSERVATION_SYSTEM
            context = dict(task.context)
            context["rendered_images"] = [i.to_dict() for i in images]
            if (task.context or {}).get("extraction_contract") == "dimension_individual":
                from .skill_dimension import dimension_extraction_user_prompt

                user = dimension_extraction_user_prompt(context)
            else:
                user = observation_extraction_user_prompt(context)
        elif task.task_kind == VTASK_CANDIDATE_VERIFY:
            system = VERIFICATION_SYSTEM
            context = dict(task.context)
            context["rendered_images"] = [i.to_dict() for i in images]
            user = verification_user_prompt(context)
        else:
            system = COMPARISON_SYSTEM
            context = dict(task.context)
            context["rendered_images"] = [i.to_dict() for i in images]
            user = comparison_user_prompt(context)
        fingerprint = stable_hash(
            "vreq", PROMPT_VERSION, VISUAL_SCHEMA_VERSION, task.dedupe_key,
            tuple(i.render_id for i in images),
        )
        return VisionRequest(
            task_kind=task.task_kind,
            request_fingerprint=fingerprint,
            prompt_version=PROMPT_VERSION,
            response_schema_version=VISUAL_SCHEMA_VERSION,
            system_prompt=system,
            user_prompt=user,
            images=list(images),
            context=task.context,
            max_output_tokens=resolve_max_output_tokens(
                task.task_kind,
                self.vision_config.max_output_tokens,
                thinking=self.vision_config.thinking,
                reasoning_effort=self.vision_config.reasoning_effort,
            ),
            timeout_s=self.vision_config.timeout_s,
        )

    def _discovery_context(self, task: PlannedTask) -> dict:
        run_id = task.context.get("run_id")
        context = dict(task.context)
        if task.page_uid:
            context.update(self._page_text_context(task.page_uid))
        return context

    def _page_text_context(self, page_uid: str, limit: int = 60) -> dict:
        rows = self.db.get_spans(page_uid, limit=limit)
        texts = [r["text"] for r in rows if r["text"] and r["text"].strip()]
        markers = [
            {"label": m["marker_label"], "kind": m["marker_kind"]}
            for m in self.db.conn.execute(
                "SELECT marker_label, marker_kind FROM markers WHERE page_uid = ? LIMIT 40",
                (page_uid,),
            )
        ]
        refs = [
            {"identifier": r["normalized_identifier"], "type": r["reference_type"],
             "status": r["resolution_status"]}
            for r in self.db.conn.execute(
                'SELECT normalized_identifier, reference_type, resolution_status FROM "references" '
                'WHERE page_uid = ? LIMIT 40', (page_uid,),
            )
        ]
        return {
            "extracted_text_sample": texts,
            "extracted_markers": markers,
            "extracted_references": refs,
        }

    def _page_source_text(self, page_uid: str | None) -> str:
        """Concatenated extracted text for a page (untrusted corroborating evidence)."""
        if not page_uid:
            return ""
        rows = self.db.conn.execute(
            "SELECT text FROM text_spans WHERE page_uid = ? ORDER BY block_no, line_no, span_no",
            (page_uid,),
        ).fetchall()
        return "\n".join(r["text"] for r in rows if r["text"])

    # -- storing validated output ------------------------------------------
    def _discovery_source_context(self, run_id: str, page_uid: str) -> tuple[str | None, str | None, int | None]:
        from .identity_guard import effective_identity

        ident = self.index_store.get_identity_for_page(run_id, page_uid)
        source_identifier = (
            effective_identity(ident)["full_identifier"] if ident is not None else None
        )
        meta = self._page_meta(run_id).get(page_uid, {})
        return source_identifier, meta.get("rel_path"), meta.get("page_index")

    def _record_low_trust_observation_regions(
        self, visual_run_id, run_id, page_uid, task_id, observations
    ) -> None:
        """Queue quarantined/unreadable observations for higher-resolution review.

        Shared by discovery and comparison extraction so both paths use identical
        provenance, reason, geometry and status. A low-trust observation is never
        trusted and is never silently dropped: a ``REGION_UNREADABLE`` region is
        recorded at its coordinates for a bounded re-inspection.
        """
        for obs in observations:
            if obs.validation_status not in _LOW_TRUST_STATUSES:
                continue
            pdf_rect = (
                [obs.pdf_x, obs.pdf_y, obs.pdf_x, obs.pdf_y]
                if obs.pdf_x is not None and obs.pdf_y is not None else None
            )
            self.store.record_region(
                visual_run_id, run_id, page_uid=page_uid, task_id=task_id,
                observation_id=None, source="quarantined_identifier",
                reason=obs.validation_note, pdf_rect=pdf_rect,
                image_rect=None, status=REGION_UNREADABLE,
            )

    def _store_discovery(
        self, vrun, task, task_id, obj, ctx, render, source_identifier, input_fingerprint
    ) -> None:
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        outcome = validate_discovery(obj, ctx)
        for obs in outcome.observations:
            self.store.record_observation(
                visual_run_id, run_id, task_id=task_id,
                render_id=None, page_uid=ctx.page_uid, source_identifier=source_identifier,
                obs=obs, provider=vrun["provider"], model=vrun["model"],
                prompt_version=vrun["prompt_version"],
                response_schema_version=vrun["response_schema_version"],
                input_fingerprint=input_fingerprint,
            )
        for sym in outcome.symbols:
            self.store.record_symbol(visual_run_id, None, ctx.page_uid, sym)
            # Quarantined / overview-only short markers are preserved but queued
            # for a higher-resolution re-inspection instead of being trusted.
            if getattr(sym, "validation_status", None) in _LOW_TRUST_STATUSES:
                pdf_rect = (
                    [sym.pdf_x, sym.pdf_y, sym.pdf_x, sym.pdf_y]
                    if sym.pdf_x is not None and sym.pdf_y is not None else None
                )
                image_rect = (
                    [sym.image_x, sym.image_y, sym.image_x, sym.image_y]
                    if sym.image_x is not None and sym.image_y is not None else None
                )
                self.store.record_region(
                    visual_run_id, run_id, page_uid=ctx.page_uid, task_id=task_id,
                    observation_id=None, source="quarantined_short_label",
                    reason=sym.validation_note, pdf_rect=pdf_rect,
                    image_rect=image_rect, status=REGION_UNREADABLE,
                )
        for pot in outcome.potential:
            shim = _potential_as_observation(pot)
            self.store.record_observation(
                visual_run_id, run_id, task_id=task_id, render_id=None, page_uid=ctx.page_uid,
                source_identifier=source_identifier, obs=shim, provider=vrun["provider"],
                model=vrun["model"], prompt_version=vrun["prompt_version"],
                response_schema_version=vrun["response_schema_version"],
                input_fingerprint=input_fingerprint,
            )
        # Persist model-requested higher-resolution regions and quarantined
        # identifier observations so coverage can report them and a follow-up
        # pass can render a crop of exactly those areas.
        for region in outcome.regions:
            self.store.record_region(
                visual_run_id, run_id, page_uid=ctx.page_uid, task_id=task_id,
                observation_id=None, source="model_requested",
                reason=region.get("reason"), pdf_rect=region.get("pdf_rect"),
                image_rect=region.get("image_rect"), status=REGION_REQUIRED,
            )
        self._record_low_trust_observation_regions(
            visual_run_id, run_id, ctx.page_uid, task_id, outcome.observations,
        )
        # Quarantined *potential* inconsistencies live in ``outcome.potential``
        # (validated separately) and are excluded from finding materialisation;
        # record them too so they cannot silently disappear and are queued for a
        # higher-resolution re-inspection.
        for pot in outcome.potential:
            if pot.validation_status == VALID_QUARANTINED:
                pdf_rect = (
                    [pot.pdf_x, pot.pdf_y, pot.pdf_x, pot.pdf_y]
                    if pot.pdf_x is not None and pot.pdf_y is not None else None
                )
                image_rect = (
                    [pot.image_x, pot.image_y, pot.image_x, pot.image_y]
                    if pot.image_x is not None and pot.image_y is not None else None
                )
                self.store.record_region(
                    visual_run_id, run_id, page_uid=ctx.page_uid, task_id=task_id,
                    observation_id=None, source="quarantined_identifier",
                    reason=pot.validation_note, pdf_rect=pdf_rect,
                    image_rect=image_rect, status=REGION_UNREADABLE,
                )

    def _store_observation_extraction(
        self, vrun, task, task_id, obj, ctx, rendered, source_identifier, input_fingerprint
    ) -> None:
        """Stage A–C: validate and persist ONE side's structured observations.

        Successfully read observations are persisted regardless of the other
        side; a missing field on the other side never causes this side to be
        discarded. Quarantined values are retained but excluded from comparison.
        """
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        group = task.context.get("comparison_group")
        role = task.context.get("comparison_role")
        skill_id = getattr(task, "skill_id", None)
        skill_version = getattr(task, "skill_version", None)
        if (task.context or {}).get("extraction_contract") == "dimension_individual":
            # Phase 8: the dimension-consistency skill's own output contract. The
            # model's declared value/unit/element are validated deterministically
            # and persisted with the skill provenance.
            from .skill_dimension import detect_default_unit, validate_dimension_observations

            observations = validate_dimension_observations(
                obj, page_uid=ctx.page_uid, source_identifier=source_identifier,
                comparison_group=group, comparison_role=role,
                default_unit=detect_default_unit(self.db, run_id),
            )
            regions: list = []
        else:
            outcome = validate_observation_extraction(
                obj, ctx, comparison_group=group, comparison_role=role,
            )
            # Phase 4E.3: recover a well-formed (element, property, value) observation
            # from an adjacent element-label + value fragment pair. Raw observations
            # are preserved; the derived rows are additive and flagged as derived.
            derived = consolidate_fragmented_observations(
                outcome.observations,
                page_uid=ctx.page_uid,
                comparison_group=group,
                comparison_role=role,
            )
            observations = outcome.observations + derived
            regions = outcome.regions
        for obs in observations:
            self.store.record_observation(
                visual_run_id, run_id, task_id=task_id, render_id=None,
                page_uid=ctx.page_uid, source_identifier=source_identifier,
                obs=obs, provider=vrun["provider"], model=vrun["model"],
                prompt_version=vrun["prompt_version"],
                response_schema_version=vrun["response_schema_version"],
                input_fingerprint=input_fingerprint,
                skill_id=skill_id, skill_version=skill_version,
            )
        for region in regions:
            self.store.record_region(
                visual_run_id, run_id, page_uid=ctx.page_uid, task_id=task_id,
                observation_id=None, source="model_requested",
                reason=region.get("reason"), pdf_rect=region.get("pdf_rect"),
                image_rect=region.get("image_rect"), status=REGION_REQUIRED,
            )
        self._record_low_trust_observation_regions(
            visual_run_id, run_id, ctx.page_uid, task_id, observations,
        )

    def _salvage_truncated_response(
        self, vrun, task, task_id, response, ctx, source_identifier, input_fingerprint
    ) -> int:
        """Persist fully-formed observations from a truncated response.

        Returns the number of salvaged observations. This never marks the task
        successful and never counts as visual coverage; it only preserves
        complete work (bounded) from before the truncation point. Only numeric
        value/observation objects are salvaged; no potential-inconsistency is
        promoted from an incomplete response.
        """
        if task.task_kind not in (
            VTASK_PAGE_OVERVIEW, VTASK_TILE, VTASK_REGION_DISCOVERY,
            VTASK_OBSERVATION_EXTRACT,
        ):
            return 0
        raw_objects = salvage_truncated_objects(response.text or "", "observations")
        if not raw_objects:
            return 0
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        if task.task_kind == VTASK_OBSERVATION_EXTRACT:
            group = (task.context or {}).get("comparison_group")
            role = (task.context or {}).get("comparison_role")
            if (task.context or {}).get("extraction_contract") == "dimension_individual":
                from .skill_dimension import detect_default_unit, validate_dimension_observations

                obs_list = validate_dimension_observations(
                    {"observations": raw_objects}, page_uid=ctx.page_uid,
                    source_identifier=source_identifier,
                    comparison_group=group, comparison_role=role,
                    default_unit=detect_default_unit(self.db, run_id),
                )

                class _Outcome:
                    observations = obs_list
                    regions: list = []

                outcome = _Outcome()
            else:
                outcome = validate_observation_extraction(
                    {"observations": raw_objects}, ctx,
                    comparison_group=group, comparison_role=role,
                )
        else:
            outcome = validate_discovery({"observations": raw_objects}, ctx)
        count = 0
        for obs in outcome.observations:
            # A salvaged row is advisory only: it must never be presented as a
            # complete reading of the sheet.
            obs.requires_further_inspection = True
            note = "salvaged from a truncated response; sheet coverage is incomplete"
            obs.validation_note = (
                f"{obs.validation_note}; {note}" if obs.validation_note else note
            )
            self.store.record_observation(
                visual_run_id, run_id, task_id=task_id, render_id=None,
                page_uid=ctx.page_uid, source_identifier=source_identifier,
                obs=obs, provider=vrun["provider"], model=vrun["model"],
                prompt_version=vrun["prompt_version"],
                response_schema_version=vrun["response_schema_version"],
                input_fingerprint=input_fingerprint,
                skill_id=getattr(task, "skill_id", None),
                skill_version=getattr(task, "skill_version", None),
            )
            count += 1
        return count

    def _store_verification(self, vrun, task, obj, *, both_sides_available, render, request, response) -> None:
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        finding_id = task.finding_id
        finding = self.findings_store.get_finding(finding_id) if finding_id else None
        assessment = validate_verification(obj, both_sides_available=both_sides_available)
        self.store.upsert_assessment(
            visual_run_id, run_id, finding_id or 0,
            finding["finding_fingerprint"] if finding else "",
            assessment, observation_id=None, provider=vrun["provider"], model=vrun["model"],
            prompt_version=vrun["prompt_version"],
            source_evidence=task.context,
            target_evidence={"target_page_uid": task.target_page_uid,
                             "available": both_sides_available},
        )

    def _store_comparison(self, vrun, task, obj, *, both_sides_available, response, request) -> None:
        visual_run_id = vrun["visual_run_id"]
        run_id = vrun["run_id"]
        cmp = validate_comparison(obj, both_sides_available=both_sides_available)
        group = (task.context or {}).get("comparison_group")
        # Stages D–E: the deterministic comparison prefers the independently
        # persisted per-side observations (reused, no extra cloud call) over the
        # single comparison response.
        source_pairs = self._persisted_side_observations(
            visual_run_id, task.page_uid, CMP_ROLE_SOURCE, group
        )
        target_pairs = self._persisted_side_observations(
            visual_run_id, task.target_page_uid, CMP_ROLE_TARGET, group
        )
        source_obs, source_row = (source_pairs[0] if source_pairs else (None, None))
        target_obs, target_row = (target_pairs[0] if target_pairs else (None, None))
        result = self._deterministic_comparison(
            run_id, task, cmp=cmp, source_pairs=source_pairs, target_pairs=target_pairs,
        )
        cross = cross_check_verdict(
            cmp.outcome, result, both_sides_examined=cmp.both_sides_examined,
        )
        # Stage F + completeness/uncertainty tracking (independent flags).
        source_value_extracted = bool(source_obs and source_obs.observed_label)
        target_value_extracted = bool(target_obs and target_obs.observed_label)
        missing_side = None
        if not source_value_extracted and task.page_uid:
            missing_side = ("source", task.page_uid, task.region)
        elif not target_value_extracted and task.target_page_uid:
            missing_side = ("target", task.target_page_uid, task.target_region)
        followup_required = bool(
            missing_side
            and result.outcome in (DCMP_INSUFFICIENT, DCMP_NOT_COMPARABLE)
        )
        state = derive_comparison_state(result, cross)
        completeness = build_completeness(
            source_evidence_available=bool(
                source_obs or (task.context or {}).get("source_region_known")
            ),
            target_evidence_available=bool(
                target_obs or (task.context or {}).get("target_region_known")
            ),
            source_value_extracted=source_value_extracted,
            target_value_extracted=target_value_extracted,
            identity_established=            completeness_identity_established(result),
            unit_datum_compatible=unit_datum_compatibility_established(result),
            deterministic_completed=result.outcome != DCMP_ERROR,
            model_interpretation_completed=cmp.outcome in (
                CMP_CONSISTENT, CMP_CONTRADICTION, CMP_INSUFFICIENT,
            ),
            disagreement=cross.conflicting,
            followup_required=followup_required,
            state=state,
        )
        self.store.record_comparison(
            visual_run_id, run_id, source_page_uid=task.page_uid,
            target_page_uid=task.target_page_uid,
            relationship_edge_id=task.relationship_edge_id,
            both_sides_examined=cmp.both_sides_examined, cmp=cmp, observation_id=None,
            comparison_type=result.comparison_type,
            deterministic_outcome=result.outcome,
            disagreement_status=cross.status,
            deterministic=result.to_dict(),
            rule_version=COMPARISON_RULE_VERSION,
            comparison_state=state,
            completeness=completeness,
            source_observation_id=int(source_row["observation_id"]) if source_row else None,
            target_observation_id=int(target_row["observation_id"]) if target_row else None,
            followup_required=followup_required,
            source_region=task.region,
            target_region=task.target_region,
        )
        if followup_required and missing_side is not None:
            # A bounded, targeted follow-up: record exactly the missing side's
            # region (never regenerate the whole comparison). ``visual-followups``
            # surfaces it and renders a higher-resolution crop.
            _role, page_uid, region = missing_side
            rect = region or {}
            self.store.record_region(
                visual_run_id, run_id, page_uid=page_uid, task_id=None,
                observation_id=None, source="comparison_missing_observation",
                reason=(
                    f"comparison needs {_role}-side structured value for group "
                    f"{group or 'unknown'}"
                ),
                pdf_rect=(
                    [rect.get("anchor_x"), rect.get("anchor_y"),
                     rect.get("anchor_x"), rect.get("anchor_y")]
                    if rect.get("anchor_x") is not None else None
                ),
                image_rect=None, status=REGION_REQUIRED,
            )
        if cross.conflicting:
            # Make the disagreement durable and visible; it must not disappear
            # into a generic successful result.
            self.db.add_event(
                run_id, "visual_verdict_disagreement",
                f"comparison {result.comparison_type}: model={cmp.outcome} "
                f"deterministic={result.outcome} ({cross.note})",
            )
        # Graph extension: only a *verified agreeing* cross-reference becomes a
        # queryable visual link. An unsupported model claim (no comparable
        # evidence) and a model/evidence conflict are never trusted links.
        if (
            task.target_page_uid
            and cmp.outcome in ("consistent", "contradiction")
            and cross.status == DISAGREE_AGREE
        ):
            self.store.record_link(
                visual_run_id, run_id, source_page_uid=task.page_uid,
                target_identifier=task.context.get("target_drawing"),
                target_page_uid=task.target_page_uid, link_kind="visual_reference",
                observation_id=None, confidence=cmp.confidence,
            )

    def _persisted_side_observations(self, visual_run_id, page_uid, role, group):
        """Return every persisted structured observation for one comparison side.

        Ranked most-complete-first so ``[0]`` is the natural representative for
        storage/identity, while the full list lets the deterministic layer search
        for a genuinely compatible *pair* instead of comparing one arbitrarily
        picked row from each side (the Phase 4E root cause).
        """
        if not page_uid or not group:
            return []
        rows = self.store.list_structured_observations(
            visual_run_id, page_uid=page_uid, comparison_group=group,
            comparison_role=role,
        )
        if not rows:
            return []

        def _rank(row):
            complete = int(bool(row["element_identifier"])) + int(bool(row["property_name"]))
            value = int(bool(row["text_seen"] or row["target_identifier"]))
            # Content-derived final tie-break (not insertion-ordered
            # observation_id) so a concurrent run selects the same
            # representative as a serial run for equally-ranked observations.
            return (-complete, -value, _row_fingerprint(row), int(row["observation_id"]))

        out = []
        for row in sorted(rows, key=_rank):
            structured = {}
            parsed = _loads(row["comparison_json"]) or {}
            if isinstance(parsed, dict):
                structured = parsed.get("structured") or {}
            localized = row["pdf_x0"] is not None or row["pdf_y0"] is not None
            level = structured.get("evidence_level") or evidence_level_for(
                row["validation_status"], localized=localized,
                source_corroborated=bool(structured.get("native_text_corroborated")),
            )
            observed_label = _measurement_label(
                row["text_seen"] or row["target_identifier"], row["unit"]
            )
            # The model may have embedded the element mark in the value string
            # while also setting element_identifier; read the clean measurement out.
            observed_label = strip_element_from_measurement(
                observed_label, row["element_identifier"]
            )
            obs = StructuredObservation(
                comparison_type=row["comparison_type"],
                observed_label=observed_label,
                page_uid=row["page_uid"],
                source_identifier=row["source_identifier"],
                view_context=row["view_label"],
                element_identifier=row["element_identifier"],
                property_name=row["property_name"],
                unit=row["unit"],
                datum=row["datum"],
                pdf_x=row["pdf_x0"],
                pdf_y=row["pdf_y0"],
                image_evidence="persisted_observation",
                native_text_corroborated=bool(structured.get("native_text_corroborated")),
                evidence_level=level,
                interpretation_confidence=row["confidence"],
                verification_status=row["validation_status"],
                comparison_group=row["comparison_group"],
                extra={"target_identifier": row["target_identifier"]},
            )
            out.append((obs, row))
        return out

    def _persisted_side_observation(self, visual_run_id, page_uid, role, group):
        """Backwards-compatible representative accessor (most complete row)."""
        pairs = self._persisted_side_observations(visual_run_id, page_uid, role, group)
        return pairs[0] if pairs else (None, None)

    def _select_compatible_pair(self, source_pairs, target_pairs):
        """Find the most suitable genuinely-compatible pair of persisted observations.

        Both observations must resolve to the same explicit comparison semantics
        AND pass the explicit compatibility decision. The pairing never selects
        one side's declared type for the other, never converts an elevation into a
        generic numeric measurement, and never invents an element identity to make
        a pair succeed. Numeric/elevation pairs are preferred because they carry
        the most engineering value. Returns
        ``(source_obs, target_obs, ctype, decision, source_row, target_row)`` or
        ``None`` when no compatible pair exists.
        """
        best = None
        for s_obs, s_row in source_pairs:
            for t_obs, t_row in target_pairs:
                ctype, _reason = resolve_comparison_type(s_obs, t_obs)
                if ctype is None:
                    continue
                decision = assess_compatibility(s_obs, t_obs, comparison_type=ctype)
                if not decision.compatible:
                    continue
                rank = 0 if ctype in (COMPARISON_TYPE_NUMERIC, COMPARISON_TYPE_ELEVATION) else 1
                # Content-derived tie-break so the chosen pair is independent of
                # concurrent insert order.
                key = (rank, _row_fingerprint(s_row), _row_fingerprint(t_row))
                if best is None or key < best[0]:
                    best = (key, s_obs, t_obs, ctype, decision, s_row, t_row)
        if best is None:
            return None
        return best[1:]

    def _persisted_pair_result(self, source_pairs, target_pairs, run_id, task):
        """Deterministic comparison of persisted per-side observations.

        If a genuinely compatible pair can be found it is compared. Otherwise:

        * when either side declared a **numeric/elevation** measurement, the
          comparison fails closed (``not_comparable``) — a declared technical
          measurement must never be silently replaced by an identifier fallback;
        * when the observations are only **identifier fragments** that do not pair,
          ``None`` is returned so the caller uses the authoritative Phase 2
          relationship-graph comparison instead of treating the fragment
          mismatch as a comparison failure.
        """
        pair = self._select_compatible_pair(source_pairs, target_pairs)
        if pair is not None:
            s_obs, t_obs, ctype, decision, _s_row, _t_row = pair
            result = compare_observations(s_obs, t_obs, comparison_type=ctype)
            result.detail = {**(result.detail or {}), "compatibility": decision.to_dict()}
            return result
        all_obs = [o for o, _ in source_pairs] + [o for o, _ in target_pairs]
        if any(o.comparison_type in (COMPARISON_TYPE_NUMERIC, COMPARISON_TYPE_ELEVATION)
               for o in all_obs):
            rep_s = source_pairs[0][0] if source_pairs else None
            rep_t = target_pairs[0][0] if target_pairs else None
            return incomparable_semantics_result(
                rep_s, rep_t,
                "declared numeric/elevation observations are not compatible on both "
                "sides; no declared technical measurement may be replaced by an "
                "identifier fallback",
            )
        return None

    def _deterministic_comparison(
        self, run_id: str, task, cmp=None, *, source_pairs=None, target_pairs=None
    ) -> ComparisonResult:
        """Deterministically compare the two sides of a cross-drawing task.

        Signals, in preference order:

        * **Independently persisted per-side observations** (Phase 4D.1): a
          genuinely compatible pair of structured observations (same explicit
          semantics + compatible element/property/unit/datum) is compared
          directly.
        * **Reference-target agreement** from the Phase 2 relationship graph:
          used when the persisted observations are only identifier fragments that
          do not form a compatible pair. The graph is the authoritative source for
          a cross-drawing reference.
        * **Model-observed measurement/elevation** built from the comparison
          response's structured fields, used when no per-side observations exist.

        A numeric/elevation comparison is never invented: a declared but
        incompatible measurement fails closed rather than being masked by a
        matching reference number.
        """
        source_pairs = source_pairs or []
        target_pairs = target_pairs or []
        if source_pairs and target_pairs:
            result = self._persisted_pair_result(source_pairs, target_pairs, run_id, task)
            if result is not None:
                return result
            # Identifier-fragment observations only: the relationship graph is the
            # authoritative comparison subject for a cross-drawing reference.
            graph = self._reference_target_comparison(run_id, task)
            if graph.outcome != DCMP_INSUFFICIENT or graph.comparable:
                return graph
            return graph
        if source_pairs or target_pairs:
            present = (source_pairs[0][0] if source_pairs else target_pairs[0][0])
            ctype = present.comparison_type or COMPARISON_TYPE_NUMERIC
            return compare_observations(None, None, comparison_type=ctype)
        model_result = self._model_observed_comparison(task, cmp)
        if model_result is not None:
            return model_result
        return self._reference_target_comparison(run_id, task)

    def _reference_target_comparison(self, run_id: str, task) -> ComparisonResult:
        """Compare the reference's stated target against the target page identity.

        Both observations share one element (the reference relationship) and one
        property, so a difference is only reported when they are genuinely
        comparable.
        """
        ctx = task.context or {}
        source_drawing = ctx.get("source_drawing")
        target_drawing = ctx.get("target_drawing")
        ref_id = ctx.get("reference_id")
        claimed = None
        if ref_id is not None:
            row = self.db.conn.execute(
                'SELECT normalized_identifier, raw_identifier FROM "references" '
                'WHERE reference_id = ?',
                (ref_id,),
            ).fetchone()
            if row is not None:
                claimed = row["normalized_identifier"] or row["raw_identifier"]
        element = (
            f"reference:{ref_id}" if ref_id is not None
            else f"link:{source_drawing or task.page_uid}->{target_drawing or task.target_page_uid}"
        )
        source_obs = StructuredObservation(
            comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
            observed_label=claimed or "",
            page_uid=task.page_uid,
            source_identifier=source_drawing,
            element_identifier=element,
            property_name="referenced_target",
            evidence_level=OBS_EVIDENCE_VERIFIED,
            image_evidence="relationship_graph",
            native_text_corroborated=bool(claimed),
        )
        target_obs = StructuredObservation(
            comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
            observed_label=target_drawing or "",
            page_uid=task.target_page_uid,
            source_identifier=target_drawing,
            element_identifier=element,
            property_name="referenced_target",
            evidence_level=OBS_EVIDENCE_VERIFIED,
            image_evidence="drawing_identity",
            native_text_corroborated=bool(target_drawing),
        )
        return compare_observations(source_obs, target_obs)

    def _model_observed_comparison(self, task, cmp) -> ComparisonResult | None:
        """Build a numeric/elevation comparison from the model's structured fields.

        Returns ``None`` when the model did not declare a numeric/elevation
        comparison (so the reference-target signal is used instead). Missing
        element/property/value/evidence is never filled in: the comparison is
        then reported as ``insufficient_evidence``.
        """
        ctype = getattr(cmp, "comparison_type", None) if cmp is not None else None
        if ctype not in (COMPARISON_TYPE_NUMERIC, COMPARISON_TYPE_ELEVATION):
            return None
        ctx = task.context or {}
        source_element = getattr(cmp, "source_element_identifier", None)
        target_element = getattr(cmp, "target_element_identifier", None)
        prop = getattr(cmp, "property", None)
        source_value = getattr(cmp, "source_value", None)
        target_value = getattr(cmp, "target_value", None)
        both = bool(getattr(cmp, "both_sides_examined", False))
        if not (source_element and target_element and prop
                and source_value and target_value and both):
            # Declared a numeric/elevation comparison but did not supply the
            # identity/values/visibility required. Never invent them.
            return compare_observations(None, None, comparison_type=ctype)
        source_obs = StructuredObservation(
            comparison_type=ctype,
            observed_label=strip_element_from_measurement(
                _measurement_label(source_value, getattr(cmp, "source_unit", None)),
                source_element,
            ),
            page_uid=task.page_uid,
            source_identifier=ctx.get("source_drawing"),
            element_identifier=source_element,
            property_name=prop,
            unit=getattr(cmp, "source_unit", None),
            datum=getattr(cmp, "source_datum", None),
            evidence_level=OBS_EVIDENCE_LOCALIZED,
            image_evidence="cross_compare",
            extra={"original_label": source_value, "declared_unit": getattr(cmp, "source_unit", None)},
        )
        target_obs = StructuredObservation(
            comparison_type=ctype,
            observed_label=strip_element_from_measurement(
                _measurement_label(target_value, getattr(cmp, "target_unit", None)),
                target_element,
            ),
            page_uid=task.target_page_uid,
            source_identifier=ctx.get("target_drawing"),
            element_identifier=target_element,
            property_name=prop,
            unit=getattr(cmp, "target_unit", None),
            datum=getattr(cmp, "target_datum", None),
            evidence_level=OBS_EVIDENCE_LOCALIZED,
            image_evidence="cross_compare",
            extra={"original_label": target_value, "declared_unit": getattr(cmp, "target_unit", None)},
        )
        return compare_observations(source_obs, target_obs, comparison_type=ctype)

    # -- engineering skills (Phase 8) ---------------------------------------
    def _identities_map(self, run_id: str) -> dict[str, dict]:
        # EV-15B-8J: the guard's effective view for every skill/routing context.
        return {
            i["page_uid"]: dict(i)
            for i in self.index_store.iter_effective_identities(run_id)
        }

    def _connected_page_pairs(self, run_id: str) -> frozenset[frozenset]:
        """Distinct relationship-connected page pairs (deterministic)."""
        from .constants import EDGE_DRAWING_MENTIONS, EDGE_DRAWING_REFERENCES

        node = {n["node_id"]: n for n in self.index_store.iter_nodes(run_id)}
        pairs: set[frozenset] = set()
        for e in self.index_store.iter_edges(run_id):
            if e["edge_type"] not in (EDGE_DRAWING_REFERENCES, EDGE_DRAWING_MENTIONS):
                continue
            s = node.get(e["src_node_id"])
            d = node.get(e["dst_node_id"])
            if s is None or d is None:
                continue
            a, b = s["page_uid"], d["page_uid"]
            if a and b and a != b:
                pairs.add(frozenset((a, b)))
        return frozenset(pairs)

    def _skill_model_fallback_pages(self, run_id: str) -> set[str]:
        """Pages where the dimension skill needs model extraction.

        A page qualifies only when it carries dimension evidence the router
        selected but whose native text does *not* already resolve comparable
        dimension annotations. An element-class specification note (such as a
        concrete-cover declaration) is comparable in its own family but does not
        resolve the page's ordinary dimension annotations, so it must not remove
        the page from the model fallback. The model remains a fallback for
        genuinely unreadable native dimensions, never a replacement for
        authoritative evidence.
        """
        from .skill_dimension import detect_default_unit, extract_native_dimensions

        identities = self._identities_map(run_id)
        default_unit = detect_default_unit(self.db, run_id)
        need: set[str] = set()
        for puid in self._page_meta(run_id):
            ident = identities.get(puid, {})
            obs = extract_native_dimensions(
                self.db, run_id, puid, ident.get("full_identifier"),
                default_unit=default_unit,
            )
            if obs and not any(
                o.comparable() and o.basis != DIM_BASIS_NATIVE_SPECIFICATION
                for o in obs
            ):
                need.add(puid)
        return need

    def _dimension_validated_observation(self, o, *, page_uid: str, comparison_group=None,
                                         comparison_role=None):
        """Build a persisted validated observation from a native dimension."""
        from .constants import (
            COMPARISON_TYPE_ELEVATION,
            COMPARISON_TYPE_NUMERIC,
            OBS_DIMENSION,
            VALID_OK,
            VALID_QUARANTINED,
        )
        from .visual_schema import ValidatedObservation

        quarantined = o.validation_status == VALID_QUARANTINED
        vo = ValidatedObservation(
            observation_type=OBS_DIMENSION,
            text_seen=o.raw_value,
            pdf_x=o.pdf_x,
            pdf_y=o.pdf_y,
            coordinate_approximate=False,
            evidence_text=o.evidence_text,
            confidence="high",
            comparison_type=(
                COMPARISON_TYPE_ELEVATION if o.family == "level" else COMPARISON_TYPE_NUMERIC
            ),
            element_identifier=o.element_identifier,
            property_name=o.property_name,
            unit=o.unit or None,
            datum=o.datum,
            normalized_value={"value": o.value, "unit": o.unit, "family": o.family},
            validation_status=o.validation_status,
            validation_note=(
                (o.validation_note or "combined/ambiguous reading quarantined for investigation")
                if quarantined else None
            ),
            comparison={"structured": {
                "direction": o.direction,
                "unit": o.unit,
                "unit_basis": o.unit_basis,
                "element_identifier": o.element_identifier,
                "property_name": o.property_name,
                "basis": o.basis,
                "family": o.family,
                "datum": o.datum,
                "quarantined": quarantined,
                "origin": "skill:dimension_consistency",
            }},
        )
        vo.comparison_group = comparison_group
        vo.comparison_role = comparison_role
        vo.compute_fingerprint(page_uid)
        return vo

    def _run_engineering_skills(self, run_id: str, visual_run_id: str, vrun) -> dict:
        """Deterministic Engineering Skills stage (Phase 8).

        Reuses the run's Phase 1/2 evidence and the existing persistence; it never
        replaces the scheduler, the model verdicts or the human-review path. It is
        idempotent: observations are content-addressed, findings are upserted by
        fingerprint and each skill records at most one provenance row per run.
        """
        from .constants import (
            PROMPT_VERSION,
            SKILL_DIMENSION_CONSISTENCY,
            SKILL_DIMENSION_CONSISTENCY_VERSION,
            SKILL_EVIDENCE_VALIDATION,
            SKILL_EVIDENCE_VALIDATION_VERSION,
            VALID_OK,
            VISUAL_SCHEMA_VERSION,
        )
        from .index_store import stable_hash
        from .cross_drawing import build_cross_drawing_graph
        from .skill_dimension import (
            build_dimension_candidate,
            compare_dimension_pairs,
            detect_default_unit,
            extract_native_dimensions,
        )
        from .skill_evidence import assess_evidence
        from .skill_router import SkillRouter
        from .skills import SkillContext, default_registry
        from .visual_discovery import build_phase3_dedupe_index

        identities = self._identities_map(run_id)
        if not identities:
            return {"enabled": True, "status": "skipped_no_index"}
        page_meta = self._page_meta(run_id)
        connected = self._connected_page_pairs(run_id)
        default_unit = detect_default_unit(self.db, run_id)
        registry = default_registry()
        # Phase 9C/D: the deterministic router decides which skills run on which
        # drawing and which related pair, and records why. It reads the same
        # stored evidence the skill pass already uses plus the cross-drawing
        # graph; it never changes what is computed, only why/how it is scheduled.
        router = SkillRouter(registry)
        graph = build_cross_drawing_graph(self.db, run_id, store=self.index_store)

        per_page: dict[str, list] = {}
        contexts: list[SkillContext] = []
        for puid in page_meta:
            ident = identities.get(puid, {})
            obs = extract_native_dimensions(
                self.db, run_id, puid, ident.get("full_identifier"),
                default_unit=default_unit,
            )
            per_page[puid] = obs
            edge_count = sum(1 for p in connected if puid in p)
            contexts.append(
                SkillContext(
                    page_uid=puid, run_id=run_id,
                    drawing_identifier=ident.get("full_identifier"),
                    drawing_category=ident.get("drawing_category"),
                    drawing_type=ident.get("drawing_type"),
                    discipline=ident.get("discipline"),
                    scale=ident.get("scale"),
                    has_native_text=True,
                    dimension_token_count=len(obs),
                    comparable_dimension_count=sum(1 for o in obs if o.comparable()),
                    # A level tag is an element identity, not a structural grid
                    # axis; keep this routing context honest. A scalar cover
                    # specification is an element-class property, not a grid span.
                    has_axis_grid=any(
                        o.element_identifier
                        and o.family != "level"
                        and o.property_name != "concrete_cover"
                        for o in obs
                    ),
                    relationship_edge_count=edge_count,
                )
            )
        routing = router.route(run_id, contexts, graph=graph)
        routed_dimension = routing.selected_pages(SKILL_DIMENSION_CONSISTENCY)
        routed_evidence = routing.selected_pages(SKILL_EVIDENCE_VALIDATION)

        all_obs = [o for obs in per_page.values() for o in obs]
        analysis = compare_dimension_pairs(all_obs, connected_pairs=connected)

        # Persist each native dimension the routed skill read, with its exact
        # skill provenance (idempotent via the observation fingerprint).
        persisted = 0
        skill_model = f"skill:{SKILL_DIMENSION_CONSISTENCY}@{SKILL_DIMENSION_CONSISTENCY_VERSION}"
        for puid in sorted(routed_dimension):
            for o in per_page.get(puid, []):
                vo = self._dimension_validated_observation(o, page_uid=puid)
                rid = self.store.record_observation(
                    visual_run_id, run_id, task_id=None, render_id=None,
                    page_uid=puid, source_identifier=o.source_identifier, obs=vo,
                    provider="deterministic", model=skill_model,
                    prompt_version=PROMPT_VERSION,
                    response_schema_version=VISUAL_SCHEMA_VERSION,
                    input_fingerprint=stable_hash(
                        "dimskill", visual_run_id, puid, o.raw_value,
                        round(o.pdf_x, 1), round(o.pdf_y, 1),
                    ),
                    skill_id=SKILL_DIMENSION_CONSISTENCY,
                    skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
                )
                if rid is not None:
                    persisted += 1

        # Materialize a candidate for every genuine numeric conflict, gated by the
        # evidence-validation skill. A candidate is never a confirmed defect.
        phase3 = self.findings_store.list_findings(run_id)
        dedupe_index = build_phase3_dedupe_index(phase3)
        created = 0
        validated_conflicts = 0
        for conflict in analysis.conflicts:
            s, t = conflict.source, conflict.target
            assessment = assess_evidence(
                source_page_uid=s.page_uid,
                source_identifier=s.source_identifier,
                pdf_x=s.pdf_x, pdf_y=s.pdf_y,
                observed_value=s.raw_value,
                evidence_text=s.evidence_text,
                explanation_is=(
                    f"{conflict.element_identifier or conflict.property_name} er "
                    f"{s.raw_value} hér en {t.raw_value} á móti."
                ),
                related_drawings=[t.source_identifier] if t.source_identifier else [],
                native_text_corroborated=True,
                validation_status=VALID_OK,
            )
            if not assessment.materialize:
                self.db.add_event(
                    run_id, "visual_skill_candidate_suppressed",
                    f"dimension conflict {conflict.element_identifier!r} suppressed by "
                    f"evidence validation: {'; '.join(assessment.reasons)}",
                )
                continue
            validated_conflicts += 1
            meta = page_meta.get(s.page_uid, {})
            candidate = build_dimension_candidate(
                conflict, run_id=run_id,
                source_identifier=s.source_identifier,
                rel_path=meta.get("rel_path"), page_index=meta.get("page_index"),
                target_identifier=t.source_identifier,
                dedupe_index=dedupe_index,
            )
            candidate.comparison["evidence_classification"] = assessment.classification
            candidate.comparison["evidence_validation"] = assessment.to_dict()
            vid, is_new = self.store.upsert_visual_finding(
                visual_run_id, run_id, fingerprint=candidate.fingerprint,
                category=candidate.category, confidence=candidate.confidence,
                severity=candidate.severity, title_is=candidate.title_is,
                summary_is=candidate.summary_is, detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison, observation_id=None,
                provider="deterministic", model=skill_model,
                prompt_version=PROMPT_VERSION,
                response_schema_version=VISUAL_SCHEMA_VERSION,
                duplicate_of_finding_id=candidate.duplicate_of_finding_id,
                duplicate_group_key=candidate.duplicate_group_key,
                skill_id=SKILL_DIMENSION_CONSISTENCY,
                skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            )
            if is_new:
                created += 1

        self._record_skill_run_once(
            visual_run_id, run_id,
            skill_id=SKILL_DIMENSION_CONSISTENCY,
            skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            parameters={"default_unit": default_unit, "tolerance_mm": 0.5},
            observations=persisted,
            comparisons=len(analysis.conflicts) + len(analysis.equal_pairs),
            candidates=created,
            detail={
                "conflicts": len(analysis.conflicts),
                "equal_pairs": len(analysis.equal_pairs),
                "incomparable": len(analysis.incomparable),
                "refused_unrelated_pairs": len(analysis.refused_unrelated),
                "incompatible_pairs": len(analysis.incompatible_pairs),
                "unpaired": len(analysis.unpaired),
                "pages_routed": sorted(routed_dimension),
                "model_fallback_pages": sorted(self._skill_model_fallback_pages(run_id)),
                # Phase 9: auditable routing plan — why each skill was selected or
                # skipped, and which related pairs were scheduled for a targeted
                # cross-drawing comparison.
                "routing": routing.summary(),
                "relationship_targets": len(
                    routing.selected_relationships(SKILL_DIMENSION_CONSISTENCY)
                ),
            },
        )
        # The evidence-validation skill records its own provenance: how many
        # candidates it admitted/classified for this run. It never re-writes an
        # existing finding.
        self._record_skill_run_once(
            visual_run_id, run_id,
            skill_id=SKILL_EVIDENCE_VALIDATION,
            skill_version=SKILL_EVIDENCE_VALIDATION_VERSION,
            parameters={"routed_pages": len(routed_evidence)},
            observations=persisted,
            comparisons=len(analysis.conflicts),
            candidates=validated_conflicts,
            detail={"admitted_candidates": validated_conflicts},
        )
        return {
            "enabled": True,
            "dimension_observations": persisted,
            "conflicts": len(analysis.conflicts),
            "equal_pairs": len(analysis.equal_pairs),
            "incomparable": len(analysis.incomparable),
            "candidates_created": created,
            "pages_routed": len(routed_dimension),
        }

    def _record_skill_run_once(self, visual_run_id, run_id, **kwargs) -> None:
        skill_id = kwargs.get("skill_id")
        skill_version = kwargs.get("skill_version")
        if skill_id and skill_version:
            # Idempotent per (skill_id, skill_version): a row already recorded for
            # this exact skill version is never duplicated. Checking the specific
            # row (not merely the latest row for the skill) keeps this correct even
            # if provenance rows for several versions exist on the same run.
            existing = self.db.conn.execute(
                "SELECT 1 FROM visual_skill_runs WHERE visual_run_id = ? AND "
                "skill_id = ? AND skill_version = ? LIMIT 1",
                (visual_run_id, skill_id, skill_version),
            ).fetchone()
            if existing is not None:
                return
        self.store.record_skill_run(visual_run_id, run_id, status="completed", **kwargs)

    # -- new-finding materialization ---------------------------------------
    def _materialize_discovery(self, run_id: str, visual_run_id: str, vrun, *,
                               skills_enabled: bool = False) -> int:
        rows = self.db.conn.execute(
            "SELECT * FROM visual_observations WHERE visual_run_id = ? AND observation_type = ? "
            "AND validation_status NOT IN (?, ?, ?, ?, ?) "
            # A deterministic order independent of insert/task order, so a
            # concurrent run materialises the same representative for each
            # consolidation group as a serial run (ids may differ; content is
            # stable). Without this, the first-inserted tile would win the
            # dedupe and concurrency could pick a different equivalent row.
            "ORDER BY page_uid, observation_fingerprint, observation_id",
            (visual_run_id, OBS_POTENTIAL_INCONSISTENCY, VALID_REJECTED, VALID_SCHEMA_ERROR,
             VALID_QUARANTINED, VALID_OVERVIEW_ONLY_SMALL_TEXT, VALID_INCOMPLETE),
        ).fetchall()
        if not rows:
            return 0
        phase3 = self.findings_store.list_findings(run_id)
        dedupe_index = build_phase3_dedupe_index(phase3)
        page_meta = self._page_meta(run_id)
        created = 0
        # Evidence gate + consolidation: an observation is never automatically a
        # finding, and repeated tiles/responses about the same issue collapse into
        # one candidate instead of producing near-duplicates.
        seen_consolidation: dict[str, int] = {}
        # Phase 4E.4: the Phase 2 reference graph is the authoritative source for
        # whether a repeated marker number really is ambiguous. Compute it once
        # per page and cache it for this materialisation pass.
        marker_maps: dict[str, tuple] = {}
        # Phase 5H: per-page reference identifiers, so a relationship/missing-target
        # hypothesis whose target is a genuine reference on the page is recognised
        # as independently grounded (and a bare marker number is not).
        allowed_maps: dict[str, set[str]] = {}
        conflict_categories = marker_target_conflict_categories()
        for row in rows:
            potential = _potential_from_row(row)
            meta = page_meta.get(row["page_uid"], {})
            structured = (_loads(row["comparison_json"]) or {})
            corroborated = bool(
                isinstance(structured, dict)
                and (structured.get("structured") or {}).get("native_text_corroborated")
            )
            page_allowed = allowed_maps.get(row["page_uid"])
            if page_allowed is None:
                page_allowed = self._allowed_identifiers(run_id, row["page_uid"])
                allowed_maps[row["page_uid"]] = page_allowed
            target_known = bool(potential.target_identifier) and (
                norm_identifier(potential.target_identifier) in page_allowed
            )
            qualification = qualify_potential(
                potential,
                validation_status=row["validation_status"],
                source_identifier=row["source_identifier"],
                target_known=target_known,
                has_coordinates=row["pdf_x0"] is not None or row["pdf_y0"] is not None,
                source_corroborated=corroborated,
            )
            if not qualification.materialize:
                # Retained as a raw observation only; never promoted.
                continue
            if skills_enabled:
                # Phase 8 evidence-validation skill: a claim supported only by
                # restating itself is unsupported and is never promoted. This can
                # only remove a promotion the model asserted, never add one, and it
                # runs only for runs created with skills enabled, so no historical
                # run is reinterpreted.
                from .skill_evidence import assess_potential_evidence

                evidence_assessment = assess_potential_evidence(
                    potential,
                    source_page_uid=row["page_uid"],
                    source_identifier=row["source_identifier"],
                    native_text_corroborated=corroborated,
                    related_drawings=(
                        [potential.target_identifier] if potential.target_identifier else []
                    ),
                )
                if evidence_assessment.is_unsupported:
                    self.db.add_event(
                        run_id, "visual_skill_candidate_suppressed",
                        f"observation {row['observation_id']} suppressed by evidence "
                        f"validation: {'; '.join(evidence_assessment.reasons)}",
                    )
                    continue
            canonical = CATEGORY_MAP.get(potential.category, "visual_other")
            if canonical in conflict_categories and row["page_uid"]:
                if row["page_uid"] not in marker_maps:
                    marker_maps[row["page_uid"]] = page_marker_target_map(
                        self.db, run_id, row["page_uid"]
                    )
                labels, targets = marker_maps[row["page_uid"]]
                if repeated_marker_conflict_refuted(
                    labels, targets, potential.evidence_text,
                ):
                    # Demonstrable legitimate repeat: the marker number(s) the
                    # hypothesis names resolve to a single target on the page.
                    # Retained as a raw observation, not promoted to a finding.
                    self.db.add_event(
                        run_id, "visual_marker_conflict_refuted",
                        f"observation {row['observation_id']} on {row['page_uid']}: "
                        f"repeated marker number resolves to a single target; "
                        f"not promoted (category {canonical})",
                    )
                    continue
            if qualification.consolidation_key in seen_consolidation:
                # Same underlying issue from another tile/response: consolidate.
                continue
            candidate = build_candidate(
                potential, run_id=run_id, source_page_uid=row["page_uid"] or "",
                source_identifier=row["source_identifier"], rel_path=meta.get("rel_path"),
                page_index=meta.get("page_index"), target_page_uids=None,
                dedupe_index=dedupe_index,
                severity=qualification.severity,
                confidence=qualification.confidence,
                consolidation_key_override=qualification.consolidation_key,
            )
            vid, is_new = self.store.upsert_visual_finding(
                visual_run_id, run_id, fingerprint=candidate.fingerprint,
                category=candidate.category, confidence=candidate.confidence,
                severity=candidate.severity, title_is=candidate.title_is,
                summary_is=candidate.summary_is, detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison, observation_id=int(row["observation_id"]),
                provider=vrun["provider"], model=vrun["model"],
                prompt_version=vrun["prompt_version"],
                response_schema_version=vrun["response_schema_version"],
                duplicate_of_finding_id=candidate.duplicate_of_finding_id,
                duplicate_group_key=candidate.duplicate_group_key,
            )
            seen_consolidation[qualification.consolidation_key] = vid
            if is_new:
                created += 1
        return created

    # -- coverage -----------------------------------------------------------
    def _update_coverage(
        self, run_id: str, visual_run_id: str, page_meta: dict, phase: str
    ) -> None:
        counts: dict[str, dict] = {}
        for t in self.db.conn.execute(
            "SELECT page_uid, task_kind, status, context_json FROM visual_tasks "
            "WHERE visual_run_id = ?",
            (visual_run_id,),
        ):
            if not t["page_uid"]:
                continue
            c = counts.setdefault(
                t["page_uid"],
                {
                    "completed": 0, "failed": 0, "pending": 0, "kinds": set(),
                    "all_by_kind": {}, "completed_by_kind": {}, "failed_by_kind": {},
                    "plan_complete": True,
                },
            )
            kind = t["task_kind"]
            c["all_by_kind"][kind] = c["all_by_kind"].get(kind, 0) + 1
            # A planner that could not reach the legibility target (or otherwise
            # reported an incomplete plan) must downgrade the page coverage even
            # when every attempted tile happened to complete.
            if kind in (VTASK_PAGE_OVERVIEW, VTASK_TILE, VTASK_REGION_DISCOVERY) and t["context_json"]:
                try:
                    ctx_obj = _loads(t["context_json"]) or {}
                except Exception:
                    ctx_obj = {}
                if ctx_obj.get("coverage_complete") is False:
                    c["plan_complete"] = False
            if t["status"] == VTASK_COMPLETED:
                c["completed"] += 1
                c["kinds"].add(kind)
                c["completed_by_kind"][kind] = c["completed_by_kind"].get(kind, 0) + 1
            elif t["status"] == VTASK_FAILED:
                c["failed"] += 1
                c["failed_by_kind"][kind] = c["failed_by_kind"].get(kind, 0) + 1
            elif t["status"] == VTASK_PENDING:
                c["pending"] += 1

        # Deeper-inspection region tracking, per page.
        regions: dict[str, dict] = {}
        for r in self.db.conn.execute(
            "SELECT page_uid, status FROM visual_regions WHERE visual_run_id = ?",
            (visual_run_id,),
        ):
            if not r["page_uid"]:
                continue
            rd = regions.setdefault(r["page_uid"], {})
            rd[r["status"]] = rd.get(r["status"], 0) + 1

        # Coverage scope follows the analysis phase. A discovery/full pass covers
        # every page (so un-run pages are honestly marked not_covered); a
        # verification/comparison pass only concerns the pages it actually
        # targeted and must not claim the rest of the collection is uncovered.
        if phase in (VIS_PHASE_DISCOVERY, VIS_PHASE_FULL):
            scope = page_meta.keys()
        else:
            scope = counts.keys()
        for puid in scope:
            c = counts.get(puid)
            reg = regions.get(puid, {})
            region_total = sum(reg.values())
            region_resolved = reg.get(REGION_RESOLVED, 0)
            region_unreadable = reg.get(REGION_UNREADABLE, 0) + reg.get(REGION_UNSUPPORTED, 0)
            if c is None:
                self.store.set_coverage(
                    visual_run_id, run_id, "page", puid, COVERAGE_NOT_COVERED,
                    {
                        "completed_tasks": 0, "failed_tasks": 0, "analysis_types": [],
                        "overview_planned": False, "overview_processed": False,
                        "tiles_required": 0, "tiles_completed": 0, "tiles_failed": 0,
                        "regions_requiring_higher_resolution": region_total,
                        "regions_resolved": region_resolved,
                        "regions_still_unreadable": region_unreadable,
                        "visual_coverage_complete": False,
                        "note": "page not processed in this pass",
                    },
                )
                continue
            kinds = sorted(c["kinds"])
            overview_planned = c["all_by_kind"].get(VTASK_PAGE_OVERVIEW, 0) > 0
            overview_processed = c["completed_by_kind"].get(VTASK_PAGE_OVERVIEW, 0) > 0
            tiles_required = c["all_by_kind"].get(VTASK_TILE, 0)
            tiles_completed = c["completed_by_kind"].get(VTASK_TILE, 0)
            tiles_failed = c["failed_by_kind"].get(VTASK_TILE, 0)
            if c["pending"]:
                status = COVERAGE_PARTIAL if c["completed"] else COVERAGE_NOT_COVERED
            elif c["failed"] and not c["completed"]:
                status = COVERAGE_FAILED
            elif c["failed"]:
                status = COVERAGE_PARTIAL
            else:
                status = COVERAGE_FULL
            # Full visual coverage requires the overview to be processed and every
            # required discovery task to complete; region_readability problems
            # downgrade it to an explicit incomplete status.
            if status == COVERAGE_FULL:
                discovery_complete = (
                    overview_processed
                    and tiles_completed == tiles_required
                    and c["failed_by_kind"].get(VTASK_TILE, 0) == 0
                    and c["pending"] == 0
                    and c["plan_complete"]
                )
                if not discovery_complete or region_unreadable:
                    status = COVERAGE_INCOMPLETE
            self.store.set_coverage(
                visual_run_id, run_id, "page", puid, status,
                {
                    "completed_tasks": c["completed"], "failed_tasks": c["failed"],
                    "analysis_types": kinds,
                    "overview_planned": overview_planned,
                    "overview_processed": overview_processed,
                    "tiles_required": tiles_required,
                    "tiles_completed": tiles_completed,
                    "tiles_failed": tiles_failed,
                    "plan_complete": c["plan_complete"],
                    "regions_requiring_higher_resolution": region_total,
                    "regions_resolved": region_resolved,
                    "regions_still_unreadable": region_unreadable,
                    "visual_coverage_complete": status == COVERAGE_FULL,
                    "note": (
                        "Full tile processing is not the same as detecting every "
                        "engineering discrepancy; coverage counts inspection, not findings."
                    ),
                },
            )

    # -- helpers ------------------------------------------------------------
    def _known_identifiers(self, run_id: str) -> set[str]:
        # EV-15B-8J: a guard-rejected sheet number is not a known identity, so a
        # validated model answer cannot be bound to it.
        ids: set[str] = set()
        for ident in self.index_store.iter_effective_identities(run_id):
            for value in (
                ident["full_identifier"], ident["normalized_identifier"],
                ident["filename_identifier"], ident["titleblock_identifier"],
            ):
                if value:
                    ids.add(norm_identifier(value))
                    ids.add(value)
        return ids

    def _allowed_identifiers(self, run_id: str, page_uid: str | None) -> set[str]:
        if not page_uid:
            return set()
        allowed: set[str] = set()
        for r in self.db.conn.execute(
            'SELECT normalized_identifier, raw_identifier FROM "references" WHERE page_uid = ?',
            (page_uid,),
        ):
            if r["normalized_identifier"]:
                allowed.add(norm_identifier(r["normalized_identifier"]))
                allowed.add(r["normalized_identifier"])
            if r["raw_identifier"]:
                allowed.add(norm_identifier(r["raw_identifier"]))
        return allowed

    def _drawing_id(self, run_id: str, page_uid: str | None) -> str | None:
        if not page_uid:
            return None
        from .identity_guard import effective_identity

        ident = self.index_store.get_identity_for_page(run_id, page_uid)
        return (
            effective_identity(ident)["full_identifier"] if ident is not None else None
        )

    def _spent(self, visual_run_id: str, extra_tasks: int = 0) -> dict:
        usage = self.store.usage_totals(visual_run_id)
        counts = self.store.task_counts(visual_run_id)
        # Terminal work plus (via ``extra_tasks``) other already-claimed in-flight
        # work. Counted exactly once: the candidate task itself is accounted for
        # by the caller's estimate, never here.
        done = (
            counts.get(VTASK_COMPLETED, 0)
            + counts.get(VTASK_FAILED, 0)
            + counts.get(VTASK_SKIPPED, 0)
        )
        return {
            "tasks": done + max(0, int(extra_tasks)),
            "images": usage["images"],
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
            "cost": usage["cost"],
        }

    def _retry_budget_exceeded(self, visual_run_id: str, task_row, budget) -> list[str]:
        """Reasons an *additional* provider attempt would breach an explicit budget.

        Returns ``[]`` when no explicit ceiling is set: the default owner analysis
        is unrestricted, so a retry that could recover a useful reading is always
        allowed. When a caller does supply a ceiling, one more call's conservative
        pre-call estimate is compared against what has already been spent. The
        estimate is a projection, not a guarantee of the final billed amount; the
        actual provider consumption is recorded separately by ``record_usage``.
        """
        if budget is None or not budget_has_limits(budget):
            return []
        caps = self.provider.capabilities()
        one = estimate_plan(
            [self._task_from_row(task_row)],
            dpi=self.vision_config.dpi,
            price_in=caps.pricing_input_per_1k,
            price_out=caps.pricing_output_per_1k,
            currency=caps.currency,
            max_image_tokens=caps.max_image_tokens,
        )
        # A format retry re-sends the same request: it consumes tokens/cost/images
        # but is NOT an additional planned task, so the task-count ceiling must
        # not suppress a recoverable retry (it is still bounded by the per-task
        # ``max_attempts`` cap). This keeps the retry gate consistent with the
        # dispatch-time task accounting.
        one.tasks = 0
        return budget_exceeded(one, self._spent(visual_run_id), budget)

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def comparison_summary(self, run_id: str, visual_run_id: str) -> dict:
        """Stage accounting for cross-drawing comparison work (Checkpoint D).

        Counts come from the persisted relationship graph and task table only;
        nothing is inferred from a model response. A run with no comparable
        relationships is reported as such and never as successful comparison.
        """
        try:
            pairs = self.planner._comparison_pairs(run_id)
        except Exception:  # noqa: BLE001 - a missing graph must not break status
            pairs = []
        relationships_present = len(pairs)
        resolved = 0
        fully_located = 0
        if relationships_present:
            try:
                rpairs = self.planner.resolved_pairs(run_id)
            except Exception:  # noqa: BLE001 - evidence lookup must not break status
                rpairs = []
            resolved = sum(1 for p in rpairs if p.get("source_region") is not None)
            fully_located = sum(
                1
                for p in rpairs
                if p.get("source_region") is not None and p.get("target_located")
            )
        states = self.store.task_kind_status_counts(visual_run_id).get(
            VTASK_CROSS_COMPARE, {}
        )
        coverage = self.store.coverage_counts(visual_run_id)
        coverage_incomplete = sum(
            coverage.get(k, 0)
            for k in (
                COVERAGE_PARTIAL,
                COVERAGE_NOT_COVERED,
                COVERAGE_FAILED,
                COVERAGE_INCOMPLETE,
            )
        ) > 0
        return summarise_comparison_stages(
            relationships_present=relationships_present,
            pairs_resolved=resolved,
            pairs_fully_located=fully_located,
            planned=sum(states.values()),
            completed=states.get(VTASK_COMPLETED, 0),
            failed=states.get(VTASK_FAILED, 0),
            skipped=states.get(VTASK_SKIPPED, 0),
            pending=states.get(VTASK_PENDING, 0),
            coverage_incomplete=coverage_incomplete,
        )

    def _followup_tasks_added(self, run_id: str, visual_run_id: str) -> int:
        """How many adaptive follow-up tasks were added after the initial plan.

        Recorded as durable ``visual_followup_enqueued`` audit events by the
        bridge, so the UI can disclose that the total workload grew (rather than
        silently moving a 100% goal-post). Events are scoped to the specific
        visual run: a project can host several sequential visual runs under the
        same ``run_id``, and one run's follow-ups must never be attributed to
        another.
        """
        total = 0
        for row in self.db.conn.execute(
            "SELECT detail FROM run_events WHERE run_id = ? AND kind = ?",
            (run_id, "visual_followup_enqueued"),
        ):
            detail = row["detail"] or ""
            data = _loads(detail)
            if isinstance(data, dict):
                # Structured payload (current writer).
                if data.get("visual_run_id") != visual_run_id:
                    continue
                try:
                    total += int(data.get("enqueued") or 0)
                except (TypeError, ValueError):
                    continue
                continue
            # Legacy free-text fallback for events written before the structured
            # payload existed. Best-effort only; new events are always JSON.
            if f"visual_run_id={visual_run_id}" not in detail:
                continue
            try:
                total += int(detail.split("enqueued=", 1)[1].split(" ", 1)[0])
            except (IndexError, ValueError):
                continue
        return total

    def _live_progress(self, vrun) -> dict:
        """Authoritative, engine-derived live progress for the UI.

        Every value comes from persisted state (task rows, model responses and
        audit events), so a fresh process reading a stopped/paused/restarted run
        restores exactly what was persisted — never a client estimate and never a
        misleading 100% while work remains.
        """
        vrid = vrun["visual_run_id"]
        counts = self.store.task_counts(vrid)
        completed = counts.get(VTASK_COMPLETED, 0)
        failed = counts.get(VTASK_FAILED, 0)
        skipped = counts.get(VTASK_SKIPPED, 0)
        running = counts.get(VTASK_RUNNING, 0)
        pending = counts.get(VTASK_PENDING, 0)
        terminal = completed + failed + skipped
        outstanding = running + pending
        total = terminal + outstanding
        # Floor (never round up) and never report 100% while any task is still
        # outstanding: a rounded 100% alongside "pending/running > 0" would
        # contradict the persisted state the same card displays.
        percent = int(100.0 * terminal / total) if total else 0
        if outstanding > 0 and percent >= 100:
            percent = 99

        # Successful model metrics are defined by the engine's own notion of a
        # usable response (``ok = 1 AND parsed_ok = 1``), not transport success: a
        # truncated/non-JSON body is transport-OK but produces no validated
        # reading. Transport successes/failures are kept as separate counters.
        resp = self.db.conn.execute(
            "SELECT COUNT(*) n, "
            "COALESCE(SUM(CASE WHEN ok = 1 AND parsed_ok = 1 THEN 1 ELSE 0 END),0) parsed_ok, "
            "COALESCE(SUM(CASE WHEN ok = 1 AND parsed_ok = 0 THEN 1 ELSE 0 END),0) parse_failed, "
            "COALESCE(SUM(CASE WHEN ok = 0 THEN 1 ELSE 0 END),0) transport_failed, "
            "COALESCE(SUM(CASE WHEN ok = 1 THEN 1 ELSE 0 END),0) transport_ok, "
            "COALESCE(SUM(CASE WHEN http_status = 429 THEN 1 ELSE 0 END),0) rate_limited, "
            "MIN(created_at) first_at, MAX(created_at) last_at "
            "FROM visual_model_responses WHERE visual_run_id = ?",
            (vrid,),
        ).fetchone()
        model_n = int(resp["n"] or 0)
        model_ok = int(resp["parsed_ok"] or 0)
        elapsed_s = None
        if resp["first_at"] and resp["last_at"]:
            try:
                t0 = datetime.fromisoformat(resp["first_at"])
                t1 = datetime.fromisoformat(resp["last_at"])
                elapsed_s = max(0.0, (t1 - t0).total_seconds())
            except ValueError:
                elapsed_s = None
        throughput = None
        eta_s = None
        if elapsed_s and elapsed_s > 0 and model_ok > 0:
            throughput = round(model_ok / elapsed_s * 60.0, 2)  # successfully parsed/min
            if outstanding > 0:
                eta_s = round(outstanding / (throughput / 60.0))

        last_ok = self.db.conn.execute(
            "SELECT task_id, created_at FROM visual_model_responses "
            "WHERE visual_run_id = ? AND ok = 1 AND parsed_ok = 1 "
            "ORDER BY response_id DESC LIMIT 1",
            (vrid,),
        ).fetchone()
        next_task = self.db.conn.execute(
            "SELECT task_kind, priority FROM visual_tasks WHERE visual_run_id = ? "
            "AND status = ? ORDER BY priority, task_id LIMIT 1",
            (vrid, VTASK_PENDING),
        ).fetchone()
        current_stage = next_task["task_kind"] if next_task is not None else None
        budget = _loads(vrun["budget_json"]) if vrun["budget_json"] else None
        max_concurrency = None
        if isinstance(budget, dict):
            max_concurrency = budget.get("max_concurrency")
        followup_added = self._followup_tasks_added(vrun["run_id"], vrid)
        status = vrun["status"]
        # A blocked run has not dispatched anything (all tasks remain pending) and
        # is resumable once its gate is satisfied, so it must not be excluded
        # merely because it is in the terminal-status set.
        resumable = (
            (status not in VISUAL_RUN_TERMINAL or status == VIS_STATUS_BLOCKED)
            and outstanding > 0
        )
        return {
            "overall": {
                "total": total,
                "completed": completed,
                "failed": failed,
                "skipped": skipped,
                "running": running,
                "pending": pending,
                "outstanding": outstanding,
                "terminal": terminal,
                "percent": percent,
                "initial_planned": total - followup_added,
                "followup_tasks_added": followup_added,
                "workload_grew": followup_added > 0,
            },
            "workers": {
                "max_concurrency": max_concurrency,
                # Bounded by the actual worker-thread count, not by the (larger)
                # in-flight claim count, so this can never read as
                # active > max_concurrency.
                "active": active_worker_count(running, max_concurrency),
            },
            "provider": {
                "requests": model_n,
                # Success = parsed AND consumed (ok=1 AND parsed_ok=1); transport
                # outcomes are reported separately so rates are never inflated by
                # malformed bodies.
                "completed": model_ok,
                "parse_failed": int(resp["parse_failed"] or 0),
                "transport_ok": int(resp["transport_ok"] or 0),
                "transport_failed": int(resp["transport_failed"] or 0),
                "failed": int(resp["parse_failed"] or 0) + int(resp["transport_failed"] or 0),
                "rate_limited": int(resp["rate_limited"] or 0),
                "retried_tasks": self.store.retry_task_count(vrid),
            },
            "timing": {
                "elapsed_s": elapsed_s,
                "throughput_tasks_per_min": throughput,
                "eta_s": eta_s,
            },
            "current_stage": current_stage,
            "last_successful_response": (
                {
                    "task_id": int(last_ok["task_id"]) if last_ok["task_id"] is not None else None,
                    "at": last_ok["created_at"],
                }
                if last_ok is not None else None
            ),
            "resumable": resumable,
            "paused": status == VIS_STATUS_PAUSED,
        }

    def status(
        self,
        run_id: str,
        visual_run_id: str | None = None,
        *,
        phase: str | None = None,
    ) -> dict:
        if self.db.get_run(run_id) is None:
            raise VisualRunNotFoundError(run_id)
        vrun = (
            self.store.get_visual_run(visual_run_id) if visual_run_id
            else self.store.latest_visual_run(run_id, phase)
        )
        if vrun is None:
            return {"run_id": run_id, "visual_run_id": None, "status": "not_started"}
        counts = self.store.task_counts(vrun["visual_run_id"])
        interrupted = self.store.interrupted_task_ids(vrun["visual_run_id"])
        return {
            "run_id": run_id,
            "visual_run_id": vrun["visual_run_id"],
            "phase": vrun["phase"],
            "status": vrun["status"],
            "provider": vrun["provider"],
            "model": vrun["model"],
            "is_live": bool(vrun["is_live"]),
            "authorized": bool(vrun["authorized"]),
            "prompt_version": vrun["prompt_version"],
            "response_schema_version": vrun["response_schema_version"],
            "manifest_fingerprint": vrun["manifest_fingerprint"],
            "task_states": counts,
            "interrupted_task_ids": interrupted,
            "interrupted_task_count": len(interrupted),
            "task_kinds": self.store.task_kind_counts(vrun["visual_run_id"]),
            "observations": self.store.observation_counts(vrun["visual_run_id"]),
            "accepted_observations": self.store.count_accepted_observations(vrun["visual_run_id"]),
            "assessments": self.store.assessment_counts(vrun["visual_run_id"]),
            "verdict_disagreements": self.store.disagreement_counts(vrun["visual_run_id"]),
            "visual_findings": len(self.store.list_visual_findings(run_id, vrun["visual_run_id"])),
            "coverage": self.store.coverage_counts(vrun["visual_run_id"]),
            "comparison_summary": self.comparison_summary(run_id, vrun["visual_run_id"]),
            "usage": self.store.usage_totals(vrun["visual_run_id"]),
            "budget": _loads(vrun["budget_json"]) if vrun["budget_json"] else None,
            "progress": self._live_progress(vrun),
        }


# ---------------------------------------------------------------------------
# Small conversion helpers
# ---------------------------------------------------------------------------


def _potential_as_observation(pot) -> SimpleNamespace:
    return SimpleNamespace(
        observation_type=OBS_POTENTIAL_INCONSISTENCY,
        view_label=None,
        text_seen=pot.evidence_text,
        target_identifier=pot.target_identifier,
        target_page_uid=None,
        comparison={"visual_category": pot.category},
        image_x=pot.image_x,
        image_y=pot.image_y,
        pdf_x=pot.pdf_x,
        pdf_y=pot.pdf_y,
        coordinate_approximate=pot.coordinate_approximate,
        evidence_text=pot.evidence_text,
        uncertainty=None,
        confidence=pot.confidence,
        explanation_is=pot.explanation_is,
        requires_further_inspection=pot.requires_further_inspection,
        validation_status=pot.validation_status,
        validation_note=pot.validation_note,
        fingerprint=pot.fingerprint,
    )


def _potential_from_row(row) -> SimpleNamespace:
    comparison = _loads(row["comparison_json"]) or {}
    return SimpleNamespace(
        category=comparison.get("visual_category", "other"),
        explanation_is=row["explanation_is"],
        evidence_text=row["text_seen"],
        target_identifier=row["target_identifier"],
        target_identifier_known=False,
        secondary_identifier=None,
        image_x=row["image_x0"],
        image_y=row["image_y0"],
        pdf_x=row["pdf_x0"],
        pdf_y=row["pdf_y0"],
        coordinate_approximate=True,
        confidence=row["confidence"],
        requires_further_inspection=bool(row["requires_further_inspection"]),
        validation_status=row["validation_status"],
        validation_note=row["validation_note"],
        fingerprint=row["observation_fingerprint"],
    )


def _measurement_label(value: str | None, unit: str | None) -> str:
    """Join a verbatim value with its declared unit for parsing.

    The model reports the unit in a separate field; the deterministic numeric
    parser reads it from the label. A unit already present in the verbatim label
    is preserved unchanged (never duplicated).
    """
    v = (value or "").strip()
    u = (unit or "").strip()
    if not u:
        return v
    if v and v[-1].isalpha():
        return v
    return f"{v} {u}".strip()


def _compute_cost(usage, caps) -> float | None:
    if usage.input_tokens is None and usage.output_tokens is None:
        return None
    if caps.pricing_input_per_1k is None and caps.pricing_output_per_1k is None:
        return None
    return round(
        (usage.input_tokens or 0) / 1000.0 * (caps.pricing_input_per_1k or 0.0)
        + (usage.output_tokens or 0) / 1000.0 * (caps.pricing_output_per_1k or 0.0),
        6,
    )


def _provider_attempts_for_task(task_row) -> int:
    """Bounded number of provider calls allowed for one task execution.

    The per-task ``max_attempts`` (planning default 2) is the persisted,
    inspectable retry budget, so the retry count is a stored property rather
    than an ad-hoc constant. It is hard-capped so a pathological stored value
    can never make a single task execution unbounded; at least one attempt is
    always allowed.
    """
    try:
        configured = int(task_row["max_attempts"])
    except (KeyError, IndexError, TypeError, ValueError):
        configured = 2
    return max(1, min(configured, _MAX_PROVIDER_ATTEMPTS_PER_TASK))


def _usage_with_attempts(response) -> dict:
    """Usage payload for storage, including the bounded-retry attempt count."""
    usage = response.usage.to_dict() if response.usage else {}
    raw = dict(usage.get("raw") or {})
    raw["provider_attempts"] = getattr(response, "attempts", 1)
    usage["raw"] = raw
    return usage


def _host_is_loopback(url: str | None) -> bool:
    """Backwards-compatible alias for :func:`vision.host_is_loopback`."""
    return host_is_loopback(url)


def _loads(value):
    if not value:
        return None
    import json

    try:
        return json.loads(value)
    except Exception:
        return None


def _row_fingerprint(row) -> str:
    """Content-derived observation fingerprint from a row, if present.

    Tolerates synthetic/test rows (plain dicts) that omit the column, so the
    deterministic tie-break degrades to the caller's remaining key rather than
    raising.
    """
    try:
        keys = row.keys()
    except AttributeError:  # pragma: no cover - defensive
        return ""
    if "observation_fingerprint" in keys:
        try:
            return row["observation_fingerprint"] or ""
        except (KeyError, IndexError, TypeError):  # pragma: no cover - defensive
            return ""
    return ""


__all__ = [
    "VisualController",
    "VisualOutcome",
    "VisualRunNotFoundError",
    "VisualRunBlockedError",
    "NotVisualizableError",
    "new_visual_run_id",
]
