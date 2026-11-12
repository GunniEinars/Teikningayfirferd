"""V2 Phase 7 — controlled development-runtime integration (DEV-only, off by default).

This is the **smallest correct path** that lets a complete V2 analysis run
end-to-end through the *existing* application infrastructure — the same
:class:`~bim_engine.storage.Database`, the same extraction/indexing pipeline, the
same durable lifecycle and the same provider abstraction — without creating a
second scheduler, a second task database, a second provider stack or a second
application.

What it deliberately reuses (adds nothing parallel):

* **Project / document ingestion** — it consumes the canonical evidence the
  shipped ``ProcessingController`` / ``IndexingController`` already produced for a
  run; it never extracts or indexes anything itself.
* **Task identity and persistence** — every requirement and every committed
  provider result goes through :class:`~bim_engine.v2_durable.V2DurableRun`
  (the additive ``v2_*`` tables, created only on an explicit opt-in), scoped by
  ``(run_id, requirement_id, plan_digest)``.
* **Concurrency** — it hands the bounded worker count to the established
  orchestrator, which runs dependency waves through its own bounded pool.
* **Pause / Stop / Resume** — cooperative cancellation (``cancel_event``) plus the
  durable ``pause``/``stop``/``cancel``/``resume``/``recover`` lifecycle.
* **Evidence provenance** — the plan digest, evidence snapshot id and provider
  request fingerprints are pinned and persisted.

Honest boundary (stated, not hidden):

* **Explicit runtime, never an end-user mode switch.** Every entry point fails
  closed unless the process declares one of two runtimes: the installed release
  shell sets ``BIM_V2_PRODUCTION=1`` for its own engine child, or a
  development/qualification process sets ``BIM_V2_DEV=1``. The ordinary user
  never selects a native/AI mode.
* **Runtime-confined data roots.** Production admits only the canonical release
  data root (``%LOCALAPPDATA%\\Teikningayfirferd``); development admits only an
  explicitly authorized synthetic root or, under a bound live consent, the DEV
  application root. Each runtime refuses the other's root, so installed
  production data can never be operated on by a development fixture (and vice
  versa).
* **Mock provider only.** Provider dispatch goes through the Phase 6 boundary,
  which refuses a *declared* live provider. The mock here is a deterministic
  scripted provider; **no network call is made** and no client content exists in
  the fixtures.
* **Reassessment without re-synthesis.** The provider pass records which
  questions its returns resolved and which regions were already investigated, so a
  subsequent round does not re-authorize equivalent work (no amplification). It
  does **not** re-run deterministic synthesis with model-produced observations as
  first-class evidence; that remains a documented Phase 6 boundary
  (``v2_provider_integration`` returns observations *for routing*, and routing
  model evidence into synthesis is out of this phase's scope).
* **Exactly-once commitment, not provider-side exactly-once.** A crash during an
  in-flight external request may make *provider-side* exactly-once execution
  impossible without provider-supported idempotency. What is guaranteed here is
  exactly-once **durable result commitment** (a committed result is never
  re-executed) plus durable reuse of a committed result.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .constants import VTASK_PAGE_OVERVIEW
from .cross_drawing import build_cross_drawing_graph
from .drawing_model import build_collection_model
from .index_store import stable_hash
from .orchestrator import (
    ORCHESTRATOR_VERSION,
    build_evidence_snapshot,
    dependency_waves,
    run_from_plan,
)
from .orchestration import SpecialistResult
from .skills import default_registry
from .specialist_planning import (
    SPECIALIST_PLANNER_VERSION,
    STATUS_BLOCKED,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_ERROR,
    STATUS_INSUFFICIENT,
    STATUS_SKIPPED,
    comparison_connected_pairs,
    plan_specialist_work,
    shared_section_annotation_pair_subjects,
)
from .storage import Database
from .v2_durable import (
    RUN_CANCELLED,
    RUN_COMPLETED,
    RUN_ERROR,
    RUN_INSUFFICIENT,
    RUN_PAUSED,
    RUN_PAUSING,
    RUN_PLANNED,
    RUN_RUNNING,
    RUN_STOPPED,
    STATE_BLOCKED,
    STATE_CANCELLED,
    STATE_COMPLETED,
    STATE_DEFERRED,
    STATE_FAILED,
    STATE_PENDING,
    STATE_RUNNING,
    STATE_UNCERTAIN,
    V2DurableCheckpoint,
    V2DurableError,
    V2DurableRun,
)
from .v2_comparison import persist_dimension_comparisons
from .v2_evidence_materialization import (
    MaterializationReport,
    existing_materialized_visual_run_id,
    materialize_provider_outcomes,
)
from .v2_finding_materialization import (
    FindingMaterializationReport,
    materialize_candidate_findings,
)
from .v2_provider_boundary import plan_provider_dispatch
from .v2_provider_integration import (
    ProviderIntegrationReport,
    dispatch_provider_requests,
)
from .vision import (
    PROVIDER_SCRIPTED,
    ImageInput,
    ScriptedVisionProvider,
    VisionConfig,
)
from .v2_localized_inspection import (
    LOCALIZED_CROP_DPI,
    LOCALIZED_INSPECTION_VERSION,
    MIN_CROP_PT,
    context_pt_for_observation_type,
    LOCALIZED_RENDER_KIND,
    plan_localized_region,
    render_localized_region,
)
from .visual_rendering import open_page_frame
from .visual_schema import ValidationContext

#: ``1.1.0`` (Stage 4C-1R): truthful cumulative accounting, plan/workload
#: projections and the request-scoped uncertain-release contract.
#: ``1.2.0`` (Stage 4C-2): optional, explicitly configured bounded concurrent
#: provider dispatch (``worker_pilot > 1``); the default remains sequential.
V2_DEV_RUNTIME_VERSION = "1.3.0"
#: The Stage 4C-2 worker-pilot contract version (configuration + invariants).
V2_WORKER_PILOT_VERSION = "1.0.0"
#: The authorized pilot worker counts.  A higher count requires the explicit
#: synthetic-only stress configuration and remains development-only.
WORKER_PILOT_COUNTS: tuple[int, ...] = (1, 2, 4)
#: Hard upper bound for a stress configuration (never an installed default).
WORKER_PILOT_STRESS_MAX = 8
#: The runtime activates only when a caller opts in explicitly *and* the process
#: sets one of the two runtime flags below. The production flag is set by the
#: installed release shell itself (never by the ordinary user); the development
#: flag remains the isolated test/qualification path.
V2_DEV_RUNTIME_ENABLED = False
#: The environment flag a development/testing process must set to enable the
#: DEV path (synthetic roots and, under a bound consent, the DEV app-data root).
ENV_V2_DEV = "BIM_V2_DEV"
#: The environment flag the installed release shell sets for its own engine
#: child process. It enables the V2 engineering layer against the canonical
#: release data root only; it never widens the synthetic/DEV roots.
ENV_V2_PRODUCTION = "BIM_V2_PRODUCTION"
#: The environment flag the *isolated qualification* shell sets for its own
#: engine child. It enables the same deterministic offline engineering layer
#: against that distribution's own configured data root. It never enables a
#: provider, a live consent or the synthetic/DEV fixture seams.
ENV_V2_QUALIFICATION = "BIM_V2_QUALIFICATION"
#: The exact data root the qualification shell authorizes for its engine child.
#: It is set by the compiled shell (never by frontend text) and must be an
#: absolute path. The engine refuses a qualification run without it.
ENV_V2_QUALIFICATION_ROOT = "BIM_V2_QUALIFICATION_ROOT"
#: An operator must explicitly authorize every directory V2 may operate on. The
#: value is a platform path-list (``os.pathsep``-separated) of disposable
#: *synthetic* roots. Nothing else is authorized, so installed production and
#: SLN21 data (whose exact path this code does not know) are excluded by
#: construction. Even a directory that is listed here is refused if it is (or
#: contains) a known installed/portable production data root.
ENV_V2_SYNTHETIC_ROOTS = "BIM_V2_SYNTHETIC_ROOTS"

#: Folder names of the known production data roots (see ``desktop/src-tauri/src/
#: paths.rs``): the installed release distribution, the isolated DEV
#: qualification distribution and the portable/development root.
_INSTALLED_FOLDER_NAME = "Teikningayfirferd"
_INSTALLED_DEV_FOLDER_NAME = "Teikningayfirferd-DEV"
_PORTABLE_FOLDER_NAME = ".teikningayfirferd"

#: The render regime for a *necessary* V2 read.
#:
#: The V2 necessary region is a *whole page* (a readability gap has no crop
#: geometry: the follow-up's only source is ``page:<uid>``). A whole-page render is
#: an orientation image, so it is labelled ``page_overview`` — the honest regime.
#: Labelling it a localized high-resolution ``region_discovery`` (as the shipped V1
#: pipeline does only for an actual *crop*) would overstate the resolution and — per
#: ``visual_schema.verify_short_label_evidence`` — would make *any* short numeric
#: label trusted without requiring any source binding, i.e. it would let a model
#: fabricate a trusted dimension. Under ``page_overview`` a short label read from a
#: whole page is quarantined (`overview_only_small_text`) rather than trusted, which
#: is the evidence-integrity-safe behaviour; a genuinely localized crop is required
#: before a short label can be trusted.
_RENDER_KIND = VTASK_PAGE_OVERVIEW


class V2DevError(RuntimeError):
    """Raised when the DEV runtime is disabled or cannot run safely."""


def dev_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Whether this process has explicitly opted into the DEV runtime.

    Fails closed: only the literal string ``"1"`` enables it. This keeps the path
    inert in a normal (installed) process even if the module is accidentally
    imported.
    """
    source = os.environ if env is None else env
    return str(source.get(ENV_V2_DEV, "")).strip() == "1"


def require_dev(env: Mapping[str, str] | None = None) -> None:
    if not dev_enabled(env):
        raise V2DevError(
            "the V2 development runtime is disabled; set "
            f"{ENV_V2_DEV}=1 in a development/test process only"
        )


def production_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Whether the installed release shell enabled the production V2 runtime.

    Fails closed: only the literal string ``"1"`` enables it. The value is set by
    the release shell on its own engine child process; the ordinary user never
    selects a mode. It admits the canonical release data root only (see
    :func:`authorize_production_data_dir`).
    """
    source = os.environ if env is None else env
    return str(source.get(ENV_V2_PRODUCTION, "")).strip() == "1"


def qualification_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Whether the isolated qualification shell enabled the local V2 runtime.

    Fails closed: only the literal string ``"1"`` enables it. The value is set by
    the compiled ``installed-dev`` shell on its own engine child. It admits the
    distribution's configured data root only (see
    :func:`authorize_qualification_data_dir`) and never a live provider.
    """
    source = os.environ if env is None else env
    return str(source.get(ENV_V2_QUALIFICATION, "")).strip() == "1"


def runtime_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Whether the production, qualification or development runtime is enabled."""
    return (
        production_enabled(env)
        or qualification_enabled(env)
        or dev_enabled(env)
    )


def require_runtime(env: Mapping[str, str] | None = None) -> None:
    """Fail closed unless a V2 runtime (production or development) is enabled."""
    if not runtime_enabled(env):
        raise V2DevError(
            "the V2 engineering runtime is disabled in this process; the installed "
            "release shell enables it for its own engine, and development tests set "
            f"{ENV_V2_DEV}=1"
        )


def validate_worker_pilot(
    worker_pilot: int | None,
    *,
    allow_stress: bool = False,
    config: Any = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Resolve the Stage 4C-2 bounded worker count (fail closed).

    * Omitted (``None``) resolves to ``1``; ``1`` is always valid and keeps the
      sequential path.
    * ``2`` and ``4`` are the authorized pilot counts.  They require the explicit
      development gate (``BIM_V2_DEV=1``) *and* an authorized synthetic data
      root, so the installed production runtime can never activate them.
    * Any other count requires ``allow_stress=True`` (an explicit synthetic-only
      stress configuration), is still development-only, and is capped at
      :data:`WORKER_PILOT_STRESS_MAX`.
    * An explicit ``0``, a negative count, a boolean and any non-integer value are
      refused. They are never silently coerced to the sequential default or
      rounded to another count.

    There is deliberately no environment variable that activates the pilot: the
    count is an explicit caller/CLI argument.
    """
    if worker_pilot is None:
        count = 1
    elif isinstance(worker_pilot, bool) or not isinstance(worker_pilot, int):
        raise V2DevError(
            "worker pilot count must be an integer (or omitted for the default 1); "
            f"got {type(worker_pilot).__name__}: {worker_pilot!r}"
        )
    else:
        count = worker_pilot
    if count < 1:
        raise V2DevError(f"worker pilot count must be >= 1, got {worker_pilot!r}")
    if count == 1:
        return 1
    require_dev(env)
    if count not in WORKER_PILOT_COUNTS:
        if not allow_stress:
            raise V2DevError(
                f"worker pilot count {count} is not an authorized pilot count "
                f"{WORKER_PILOT_COUNTS}; a higher count needs the explicit "
                "synthetic-only stress configuration"
            )
        if count > WORKER_PILOT_STRESS_MAX:
            raise V2DevError(
                f"worker pilot stress count {count} exceeds the hard bound "
                f"{WORKER_PILOT_STRESS_MAX}"
            )
    data_dir = getattr(config, "data_dir", None)
    if data_dir is None:
        raise V2DevError(
            "the worker pilot requires an authorized synthetic data directory; "
            "no data_dir is configured"
        )
    authorize_synthetic_data_dir(data_dir, env)
    return count


# ---------------------------------------------------------------------------
# Cooperative control / durable lifecycle helpers (Stage 4C-1)
# ---------------------------------------------------------------------------


def _analysis_control(config: Any, run_id: str):
    """The existing per-run cooperative control file (never a second channel)."""
    from .visual_controller import AnalysisControl

    data_dir = getattr(config, "data_dir", None)
    if data_dir is None:
        return None
    try:
        return AnalysisControl.for_run(data_dir, run_id)
    except ValueError as exc:
        raise V2DevError(str(exc)) from exc


class _CooperativeControl:
    """A ``threading.Event``-shaped adapter over cancellation *and* pause.

    The orchestrator, renderer and provider boundary already accept a
    ``cancel_event`` and call only ``is_set()`` between work items. This adapter
    lets the same safe checkpoints honour a cooperative pause without a second
    scheduler, a watcher thread or a provider-specific control path. It records
    whether the stop was caused by a pause (``pause_seen``) so the caller can
    persist ``paused`` rather than ``cancelled``.
    """

    def __init__(self, cancel_event: Any, pause_check) -> None:
        self._cancel = cancel_event
        self._pause_check = pause_check
        self._lock = threading.Lock()
        self.pause_seen = False

    def is_set(self) -> bool:
        if self._cancel is not None and self._cancel.is_set():
            return True
        if self._pause_check():
            self._mark_pause_seen()
            return True
        return False

    def cancel_requested(self) -> bool:
        """A plain, thread-safe check of the underlying cancellation event.

        Unlike :meth:`is_set` this never reads a SQLite connection, so a worker
        thread may call it safely.
        """
        return bool(self._cancel is not None and self._cancel.is_set())

    def worker_gate(self, worker_durable: V2DurableRun):
        """A per-worker dispatch gate that uses only its own connection.

        The main-thread ``is_set`` reads the main durable ledger.  A worker must
        never use another thread's ``sqlite3.Connection``, so the pause check is
        repeated against the worker's own ledger.  The cancellation Event and the
        control file are process-safe/thread-safe already.
        """
        def gate() -> bool:
            if self.cancel_requested():
                return True
            if self._pause_check(worker_durable):
                self._mark_pause_seen()
                return True
            return False

        return gate

    def _mark_pause_seen(self) -> None:
        with self._lock:
            self.pause_seen = True


def _pause_requested(control: Any, durable: V2DurableRun | None) -> bool:
    """Whether an operator pause is durably requested (file or ledger flag)."""
    try:
        if control is not None and control.requested_action() == "pause":
            return True
    except (OSError, ValueError):  # pragma: no cover - defensive
        pass
    if durable is None:
        return False
    try:
        return bool(durable.checkpoint().paused)
    except V2DurableError:
        return False


def _require_lifecycle_db(db: Database, env: Mapping[str, str] | None = None) -> Path:
    """Authorize lifecycle/status work on a run's data directory (fail closed).

    The installed release enables the production runtime and admits only the
    canonical release data root; a development process keeps the DEV gate and the
    synthetic-root allowlist. This is the same runtime/data-root contract used by
    the analysis pass, not a new authorization path.
    """
    if production_enabled(env):
        return authorize_production_data_dir(Path(db.db_path).resolve().parent, env)
    if qualification_enabled(env):
        return authorize_qualification_data_dir(
            Path(db.db_path).resolve().parent, env
        )
    return _require_authorized_db(db, env)


def _specialist_result_from_payload(raw: Mapping[str, Any]) -> SpecialistResult | None:
    """Rebuild a committed :class:`SpecialistResult` (or ``None`` if malformed)."""
    if not isinstance(raw, Mapping):
        return None
    try:
        return SpecialistResult(
            skill_id=str(raw.get("skill_id") or ""),
            skill_version=str(raw.get("skill_version") or ""),
            status=str(raw.get("status") or ""),
            candidates=tuple(
                dict(c) for c in (raw.get("candidates") or ()) if isinstance(c, Mapping)
            ),
            questions=tuple(
                dict(q) for q in (raw.get("questions") or ()) if isinstance(q, Mapping)
            ),
            evidence_refs=tuple(str(r) for r in (raw.get("evidence_refs") or ())),
            error=(str(raw["error"]) if raw.get("error") is not None else None),
            observations=tuple(
                dict(o) for o in (raw.get("observations") or ()) if isinstance(o, Mapping)
            ),
            detail=dict(raw.get("detail") or {}),
        )
    except (TypeError, ValueError):
        return None


def _committed_reuse(
    durable: V2DurableRun, plan: Any
) -> dict[str, tuple[SpecialistResult, tuple[Mapping[str, Any], ...]]]:
    """Reusable committed results for *this exact* plan/evidence identity.

    Reuse is deliberately keyed by the full plan fingerprint (which includes the
    canonical evidence state), not the source-scoped durable plan digest. After
    model evidence is materialized the plan fingerprint changes, so a
    pre-materialization deterministic result is never reused for the reassessment.
    A stale/absent ``plan_fingerprint`` (an older commit) is never reused.
    """
    fingerprint = plan.fingerprint()
    reuse: dict[str, tuple[SpecialistResult, tuple[Mapping[str, Any], ...]]] = {}
    for key, payload in durable.results().items():
        if str(payload.get("plan_fingerprint") or "") != fingerprint:
            continue
        result = _specialist_result_from_payload(payload.get("result") or {})
        if result is None:
            continue
        contradictions = tuple(
            dict(c) for c in (payload.get("contradictions") or ())
            if isinstance(c, Mapping)
        )
        reuse[key] = (result, contradictions)
    return reuse



# ---------------------------------------------------------------------------
# Synthetic data-directory authorization (fail closed)
# ---------------------------------------------------------------------------


def authorized_synthetic_roots(
    env: Mapping[str, str] | None = None,
) -> tuple[Path, ...]:
    """The explicitly authorized synthetic roots (``BIM_V2_SYNTHETIC_ROOTS``)."""
    source = os.environ if env is None else env
    raw = str(source.get(ENV_V2_SYNTHETIC_ROOTS, "") or "")
    roots: list[Path] = []
    for part in raw.split(os.pathsep):
        candidate = part.strip().strip('"')
        if not candidate:
            continue
        try:
            roots.append(Path(candidate).expanduser().resolve())
        except OSError:  # pragma: no cover - defensive
            continue
    return tuple(roots)


def _production_data_roots(env: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """Known installed/portable production data roots V2 must never touch.

    These are refused even if an operator mistakenly lists one as a synthetic
    root. An unknown production root (for example an SLN21 working copy) is
    excluded by the allowlist instead: only explicitly authorized roots are
    ever accepted.

    ``LOCALAPPDATA``/``USERPROFILE`` are read from the passed ``env`` mapping *and*
    the process environment (union), so supplying an ``env`` cannot hide the real
    installed/portable root from the deny.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    roots: list[Path] = []
    for source in sources:
        local = source.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local) / _INSTALLED_FOLDER_NAME)
            roots.append(Path(local) / _INSTALLED_DEV_FOLDER_NAME)
        home = source.get("USERPROFILE")
        if home:
            roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    # The current user's home is always considered, whatever the caller passes.
    home = os.path.expanduser("~")
    if home:
        roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    return tuple({path.resolve() for path in roots})


def _is_within(path: Path, root: Path) -> bool:
    """Whether ``path`` is ``root`` or a descendant of it (case-correct on Windows)."""
    try:
        p = os.path.normcase(os.path.abspath(str(path)))
        r = os.path.normcase(os.path.abspath(str(root)))
        return os.path.commonpath([p, r]) == r
    except ValueError:  # different drives / mixed absolute-relative
        return False


def _authorize_synthetic(resolved: Path, env: Mapping[str, str] | None = None) -> Path:
    """Shared containment check: ``resolved`` must be an authorized synthetic path.

    Fails closed. The path must be *inside* one of the explicitly authorized
    synthetic roots (``BIM_V2_SYNTHETIC_ROOTS``) and must not be, or contain, a
    known installed/portable production data root. This is the control that keeps
    V2 (including a future live synthetic pilot and the DEV offline fixture)
    operating only on disposable synthetic resources — never on installed
    production or SLN21 data.
    """
    for production in _production_data_roots(env):
        if _is_within(resolved, production) or _is_within(production, resolved):
            raise V2DevError(
                "refusing to run V2 against the installed/portable production data "
                f"root {str(production)!r}; V2 may only operate on an explicitly "
                "authorized synthetic directory"
            )
    roots = authorized_synthetic_roots(env)
    if not roots:
        raise V2DevError(
            "no authorized synthetic data root is configured; set "
            f"{ENV_V2_SYNTHETIC_ROOTS} to one or more disposable synthetic "
            "directories before running V2"
        )
    if not any(_is_within(resolved, root) for root in roots):
        raise V2DevError(
            f"path {str(resolved)!r} is not inside an authorized synthetic "
            f"root ({ENV_V2_SYNTHETIC_ROOTS}); refusing to run V2"
        )
    return resolved


def _protected_production_roots(env: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """Release + portable production data roots a live trial must never touch.

    This is :func:`_production_data_roots` **without** the DEV qualification root:
    the installed release (``Teikningayfirferd``) and the portable/development
    (``.teikningayfirferd``) roots remain inaccessible to the real-project trial,
    while the isolated DEV application root (``Teikningayfirferd-DEV``) is the one
    root a trial may operate in — and only through :func:`authorize_live_data_dir`
    under a valid, content-bound live authorization.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    roots: list[Path] = []
    for source in sources:
        local = source.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local) / _INSTALLED_FOLDER_NAME)
        home = source.get("USERPROFILE")
        if home:
            roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    home = os.path.expanduser("~")
    if home:
        roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    return tuple({path.resolve() for path in roots})


def _dev_trial_roots(env: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """The DEV qualification application data root(s) a live trial may operate in.

    ``%LOCALAPPDATA%\\Teikningayfirferd-DEV`` â€” the isolated DEV application root.
    This is the **only** non-synthetic root a development real-project trial may
    use. Empty when ``LOCALAPPDATA`` is unavailable, in which case the trial fails
    closed.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    roots: list[Path] = []
    for source in sources:
        local = source.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local) / _INSTALLED_DEV_FOLDER_NAME)
    return tuple({path.resolve() for path in roots})


def _release_data_roots(env: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """The canonical installed-release data root(s) production V2 may operate in.

    ``%LOCALAPPDATA%\\Teikningayfirferd``. Empty when ``LOCALAPPDATA`` is
    unavailable, in which case production V2 fails closed.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    roots: list[Path] = []
    for source in sources:
        local = source.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local) / _INSTALLED_FOLDER_NAME)
    return tuple({path.resolve() for path in roots})


def _qualification_runtime_root(env: Mapping[str, str] | None = None) -> Path:
    """The exact data root the compiled qualification shell authorized.

    The shell supplies it explicitly (``BIM_V2_QUALIFICATION_ROOT``); the engine
    never guesses a root. Fails closed when the value is absent, empty or not
    absolute.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    raw: str | None = None
    for source in sources:
        value = str(source.get(ENV_V2_QUALIFICATION_ROOT, "") or "").strip()
        if value:
            raw = value
            break
    if not raw:
        raise V2DevError(
            "the qualification V2 runtime has no authorized data root "
            f"({ENV_V2_QUALIFICATION_ROOT}); refusing to run"
        )
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        raise V2DevError(
            f"{ENV_V2_QUALIFICATION_ROOT} must be an absolute path; refusing to run"
        )
    return candidate.resolve()


def _foreign_trial_roots(env: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """Data roots the *other* runtime must not touch.

    In production that is the DEV qualification root and the portable/development
    root; in development it is the release and portable roots. The runtime's own
    canonical root is deliberately excluded.
    """
    sources: list[Mapping[str, str]] = [os.environ]
    if env is not None:
        sources.append(env)
    roots: list[Path] = []
    for source in sources:
        local = source.get("LOCALAPPDATA")
        home = source.get("USERPROFILE")
        if local:
            roots.append(
                Path(local)
                / (
                    _INSTALLED_DEV_FOLDER_NAME
                    if production_enabled(env)
                    else _INSTALLED_FOLDER_NAME
                )
            )
        if home:
            roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    home = os.path.expanduser("~")
    if home:
        roots.append(Path(home) / _PORTABLE_FOLDER_NAME)
    return tuple({path.resolve() for path in roots})


def authorize_production_data_dir(
    data_dir: Any, env: Mapping[str, str] | None = None
) -> Path:
    """Authorize a release data directory for the production V2 runtime.

    Fails closed unless the production runtime is enabled, ``LOCALAPPDATA`` names
    the canonical release root, and the directory lies inside it. The directory
    may not be (or contain) another distribution's root. This is the only
    non-consent path that admits a non-synthetic directory, and it never admits
    the DEV or portable root.
    """
    if not production_enabled(env):
        raise V2DevError(
            "production V2 is not enabled in this process; refusing a non-synthetic "
            "data directory"
        )
    resolved = Path(data_dir).expanduser().resolve()
    roots = _release_data_roots(env)
    if not roots:
        raise V2DevError(
            "the canonical release data root cannot be resolved (LOCALAPPDATA is "
            "unavailable); refusing production V2"
        )
    if not any(_is_within(resolved, root) for root in roots):
        raise V2DevError(
            f"path {str(resolved)!r} is not inside the canonical installed-release "
            "data root; refusing production V2"
        )
    for foreign in _foreign_trial_roots(env):
        if _is_within(resolved, foreign) or _is_within(foreign, resolved):
            raise V2DevError(
                f"refusing production V2 against another distribution's data root "
                f"{str(foreign)!r}"
            )
    return resolved


def authorize_qualification_data_dir(
    data_dir: Any, env: Mapping[str, str] | None = None
) -> Path:
    """Authorize a data directory for the isolated qualification V2 runtime.

    Fails closed unless the qualification runtime is enabled, the shell supplied
    an absolute authorized root, and the directory lies inside it. The canonical
    release root and the portable/development root are refused, so a qualification
    pass can never be widened to another distribution's data.
    """
    if not qualification_enabled(env):
        raise V2DevError(
            "qualification V2 is not enabled in this process; refusing a "
            "non-synthetic data directory"
        )
    resolved = Path(data_dir).expanduser().resolve()
    root = _qualification_runtime_root(env)
    if not _is_within(resolved, root):
        raise V2DevError(
            f"path {str(resolved)!r} is not inside the qualification data root "
            f"({str(root)!r}); refusing qualification V2"
        )
    for production in _protected_production_roots(env):
        if _is_within(resolved, production) or _is_within(production, resolved):
            raise V2DevError(
                "refusing qualification V2 against another distribution's data "
                f"root {str(production)!r}"
            )
    return resolved


def authorize_synthetic_data_dir(
    data_dir: Any, env: Mapping[str, str] | None = None
) -> Path:
    """Return the resolved data dir only if it is an authorized synthetic root.

    Fails closed. See :func:`_authorize_synthetic`. This is the control that
    keeps V2 (including a future live synthetic pilot) operating only on
    disposable synthetic projects — never on installed production or SLN21 data.
    """
    return _authorize_synthetic(Path(data_dir).expanduser().resolve(), env)


def authorize_live_data_dir(
    data_dir: Any,
    live_authorization: Any,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Authorize a run data directory for a **live real-project analysis**.

    Production (installed release) and development (DEV qualification) have
    separate, mutually exclusive roots; see :func:`authorize_production_data_dir`
    and the DEV branch below.

    This is the single, narrow relaxation that lets the *normal DEV application
    data root* work without a disposable app-root override. A directory is
    accepted when either:

    * it is inside an explicitly authorized synthetic root
      (``BIM_V2_SYNTHETIC_ROOTS``), unchanged — so offline/dev parity holds; or
    * the supplied ``live_authorization`` names it as the data root it is bound to
      (``permits_data_dir``), i.e. the operator explicitly authorized *this
      project's* engine data directory.

    The trial branch requires a real, content-bound authorization object (the
    offline/mock path passes ``live_authorization=None`` and therefore stays
    synthetic-only) **and** the bound directory must lie inside the DEV
    application data root (``%LOCALAPPDATA%\\Teikningayfirferd-DEV``); it is also
    refused when the directory is, or contains, a protected **release/portable**
    production root. So the only non-synthetic root a trial can use is the DEV
    application root — never the installed release, the portable/development root,
    or an arbitrary operator-chosen directory. Fails closed otherwise.
    """
    require_runtime(env)
    if qualification_enabled(env):
        raise V2DevError(
            "live V2 is not available in the installed qualification runtime; "
            "the qualification review is local and offline only"
        )
    resolved = Path(data_dir).expanduser().resolve()
    if production_enabled(env):
        # Production: the bound directory must be the project data directory the
        # operator authorized *and* lie inside the canonical release root. No
        # synthetic fallback exists in production.
        permits = getattr(live_authorization, "permits_data_dir", None)
        if not (callable(permits) and bool(permits(resolved))):
            raise V2DevError(
                "the production V2 data directory is not the directory bound to the "
                "live authorization; refusing to run V2"
            )
        return authorize_production_data_dir(resolved, env)
    synthetic_ok = False
    try:
        _authorize_synthetic(resolved, env)
        synthetic_ok = True
    except V2DevError:
        synthetic_ok = False
    permits = getattr(live_authorization, "permits_data_dir", None)
    trial_ok = callable(permits) and bool(permits(resolved))
    if not (synthetic_ok or trial_ok):
        raise V2DevError(
            f"path {str(resolved)!r} is neither inside an authorized synthetic root "
            f"({ENV_V2_SYNTHETIC_ROOTS}) nor the data root bound to a live "
            "authorization; refusing to run V2"
        )
    # The trial branch is confined to the DEV application data root: the enforced
    # guarantee is exactly the documented one, so a bound root anywhere else
    # (including an arbitrary operator-chosen engine root) is refused even though
    # it is not production.
    if trial_ok and not synthetic_ok:
        if not any(_is_within(resolved, root) for root in _dev_trial_roots(env)):
            raise V2DevError(
                "the data root bound to the live authorization is not inside the DEV "
                "application data root; refusing a live V2 trial outside DEV"
            )
    # Belt-and-braces for the trial branch (the synthetic branch already refused
    # these): never, under any authorization, touch a protected release/portable
    # production root or a directory that would contain one.
    for production in _protected_production_roots(env):
        if _is_within(resolved, production) or _is_within(production, resolved):
            raise V2DevError(
                "refusing to run V2 against the installed/portable production data "
                f"root {str(production)!r}; a live trial may only operate on the "
                "project data directory bound to the operator's authorization"
            )
    return resolved


def authorize_synthetic_path(
    path: Any, env: Mapping[str, str] | None = None
) -> Path:
    """Authorize an arbitrary V2 **resource** path (file or directory), DEV-gated.

    Unlike :func:`authorize_synthetic_data_dir` (which authorizes a *data*
    directory and is called by already-DEV-gated code), this entry point is the
    one used by the DEV offline *fixture* loader, so it also enforces the DEV
    gate (``BIM_V2_DEV=1``). The real path is resolved first, so a symlink or NTFS
    junction that points outside the authorized synthetic root is rejected rather
    than trusted.
    """
    require_dev(env)
    return _authorize_synthetic(Path(path).expanduser().resolve(), env)


def _require_authorized_db(db: Database, env: Mapping[str, str] | None = None) -> Path:
    """Require the DEV gate *and* an authorized synthetic data dir for ``db``."""
    require_dev(env)
    return authorize_synthetic_data_dir(Path(db.db_path).resolve().parent, env)


def _authorize_run_targets(
    config: Any,
    db: Database,
    env: Mapping[str, str] | None = None,
    *,
    live_authorization: Any = None,
) -> None:
    """Authorize **every** directory the run writes to.

    The database actually written to is authoritative; the configured data dir
    (used for rendered-image storage) is authorized too. A caller cannot authorize
    one directory and operate on another.

    Without a live authorization both directories must be synthetic. With a live,
    content-bound authorization, the project data directory it names may be the
    (non-synthetic) DEV trial root instead — see :func:`authorize_live_data_dir`.
    The branch is chosen by the *presence of an authorization*, so the offline
    fixture/mock path stays synthetic-only.
    """
    db_dir = Path(db.db_path).resolve().parent
    data_dir = getattr(config, "data_dir", None)
    if production_enabled(env):
        # Production V2 operates only on the canonical release data root. A live
        # authorization additionally binds the exact project directory; without
        # one (a native/deterministic-only pass) the release root itself is the
        # sole admitted location.
        if live_authorization is not None:
            authorize_live_data_dir(db_dir, live_authorization, env)
            if data_dir is not None:
                authorize_live_data_dir(data_dir, live_authorization, env)
        else:
            authorize_production_data_dir(db_dir, env)
            if data_dir is not None:
                authorize_production_data_dir(data_dir, env)
        return
    if qualification_enabled(env):
        # The isolated qualification runtime is local/offline by construction: it
        # admits only its own shell-authorized data root and never a live consent.
        if live_authorization is not None:
            raise V2DevError(
                "live V2 is not available in the installed qualification runtime; "
                "the qualification review is local and offline only"
            )
        authorize_qualification_data_dir(db_dir, env)
        if data_dir is not None:
            authorize_qualification_data_dir(data_dir, env)
        return
    if live_authorization is not None:
        authorize_live_data_dir(db_dir, live_authorization, env)
        if data_dir is not None:
            authorize_live_data_dir(data_dir, live_authorization, env)
        return
    authorize_synthetic_data_dir(db_dir, env)
    if data_dir is not None:
        authorize_synthetic_data_dir(data_dir, env)


# ---------------------------------------------------------------------------
# Instrumented deterministic mock provider
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProviderCall:
    """One recorded (mock) provider call, for honest telemetry."""

    request_fingerprint: str
    task_kind: str
    page_uids: tuple[str, ...]
    image_count: int
    responded: bool


class InstrumentedMockProvider(ScriptedVisionProvider):
    """A deterministic scripted provider that records every request it served.

    It is a :class:`~bim_engine.vision.VisualModelProvider` subclass with
    ``is_live = False`` and ``requires_authorization = False``, so it satisfies
    the Phase 6 boundary's "a declared live provider is refused" guard. It never
    touches the network. The recorded calls make duplicate/repeat provider work
    observable without trusting a counter the dispatcher reports.
    """

    kind = PROVIDER_SCRIPTED
    name = "v2_instrumented_mock"
    is_live = False
    requires_authorization = False

    def __init__(
        self,
        responses: dict | None = None,
        *,
        model: str = "v2-dev-mock-v1",
        responder=None,
        authorized: bool = True,
    ):
        super().__init__(
            responses or {}, model=model, responder=responder, authorized=authorized
        )
        self._lock = threading.Lock()
        self.calls: list[ProviderCall] = []
        self.served = 0
        self.missing = 0

    def analyze(self, request):
        response = super().analyze(request)
        with self._lock:
            self.calls.append(
                ProviderCall(
                    request_fingerprint=str(
                        getattr(request, "request_fingerprint", "") or ""
                    ),
                    task_kind=str(getattr(request, "task_kind", "") or ""),
                    page_uids=tuple(
                        str(getattr(i, "page_uid", "") or "")
                        for i in getattr(request, "images", ()) or ()
                    ),
                    image_count=len(getattr(request, "images", ()) or ()),
                    responded=bool(getattr(response, "ok", False)),
                )
            )
            if getattr(response, "ok", False):
                self.served += 1
            else:
                self.missing += 1
        return response

    @property
    def telemetry(self) -> dict[str, Any]:
        with self._lock:
            calls = list(self.calls)
            served, missing = self.served, self.missing
        return {
            "calls": len(calls),
            "served": served,
            "missing": missing,
            "distinct_fingerprints": len({c.request_fingerprint for c in calls}),
            "by_task_kind": _counts(c.task_kind for c in calls),
        }


def _counts(values) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[str(v)] = out.get(str(v), 0) + 1
    return dict(sorted(out.items()))


def v2_pipeline_versions() -> dict[str, str]:
    """The V2 engineering pipeline version set (single source of truth).

    Exposed here because this DEV runtime is the only module already permitted to
    consume the off-by-default V2 orchestrator/planner; the analysis-mode record
    attaches it to a run so a reader can name the exact layer that produced its
    findings. Read-only: it imports version constants and computes nothing.
    """
    from .orchestration import FOLLOWUP_NECESSITY_POLICY_VERSION
    from .orchestrator import ORCHESTRATOR_VERSION
    from .skill_dimension import DIMENSION_ADAPTER_VERSION
    from .v2_element_binding import ELEMENT_BINDING_VERSION
    from .v2_evidence_identity import V2_EVIDENCE_IDENTITY_VERSION
    from .v2_evidence_materialization import V2_EVIDENCE_MATERIALIZATION_VERSION
    from .v2_lifecycle import V2_LIFECYCLE_VERSION
    from .v2_localized_contract import LOCALIZED_CONTRACT_VERSION
    from .v2_provider_boundary import (
        V2_PROVIDER_BOUNDARY_VERSION,
        V2_REGION_READ_PROMPT_VERSION,
    )
    from .v2_response_schema import V2_RESPONSE_SCHEMA_VERSION

    return {
        "v2_dev_runtime_version": V2_DEV_RUNTIME_VERSION,
        "v2_lifecycle_version": V2_LIFECYCLE_VERSION,
        "orchestrator_version": ORCHESTRATOR_VERSION,
        "specialist_planner_version": SPECIALIST_PLANNER_VERSION,
        "followup_necessity_policy_version": FOLLOWUP_NECESSITY_POLICY_VERSION,
        "element_binding_version": ELEMENT_BINDING_VERSION,
        "dimension_adapter_version": DIMENSION_ADAPTER_VERSION,
        "v2_evidence_identity_version": V2_EVIDENCE_IDENTITY_VERSION,
        "v2_evidence_materialization_version": V2_EVIDENCE_MATERIALIZATION_VERSION,
        "v2_provider_boundary_version": V2_PROVIDER_BOUNDARY_VERSION,
        "v2_region_read_prompt_version": V2_REGION_READ_PROMPT_VERSION,
        "v2_response_schema_version": V2_RESPONSE_SCHEMA_VERSION,
        "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
        "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
    }


def pilot_content_fingerprint(snapshot: Any) -> str:
    """A content fingerprint of the exact *source* content a run would transmit.

    It binds a live-pilot authorization to the *drawing bytes* — every page's
    source-file SHA-256 under the current projection schema version — independent
    of the run id **and of any derived evidence**. Materializing validated model
    observations enriches the canonical model but transmits nothing new, so it must
    not invalidate the operator's content consent (Phase 8: the previous form mixed
    in the derived ``collection_digest``, so a materialized observation made the
    run un-resumable under its own authorization). A changed source file (or a new
    projection schema) changes the fingerprint, so a stale authorization can never
    be reused for changed content — historical authorization is not consent for
    changed files.
    """
    return stable_hash("v2-pilot-content", source_snapshot_id(snapshot))


def _snapshot_source_sha_set(snapshot: Any) -> frozenset[str]:
    """The set of source-file SHA-256 identities a run would transmit."""
    return frozenset(
        str(sha)
        for _page, sha in (getattr(snapshot, "page_source_fingerprints", ()) or ())
        if sha
    )


def _authorization_binds_to_snapshot(live_authorization: Any, snapshot: Any) -> bool:
    """Whether a live authorization binds to this run's exact source content.

    Two authorization shapes are supported:

    * the Gate B pilot authorization binds to the engine's internal
      ``pilot_content_fingerprint`` (``permits_content``); and
    * the integrated live **consent** binds to the run's exact set of source-file
      SHA-256 identities (``permits_sources``), which the desktop shell can
      compute without knowing the engine's page ids.

    Either binding is sufficient; both are verified here, at the backend provider
    boundary, before anything is rendered or transmitted.
    """
    fingerprint = pilot_content_fingerprint(snapshot)
    permits_content = getattr(live_authorization, "permits_content", None)
    if callable(permits_content) and permits_content(fingerprint):
        return True
    permits_sources = getattr(live_authorization, "permits_sources", None)
    if callable(permits_sources):
        return bool(permits_sources(_snapshot_source_sha_set(snapshot)))
    return False


# ``1.1.0``: ``dev_plan_digest`` now also covers the deterministic *native
# evidence base* (the native dimension extractor and the projection adapter), so a
# run planned against the older evidence cannot be resumed after this change.
V2_DEV_PLAN_IDENTITY_VERSION = "1.1.0"


def source_snapshot_id(snapshot: Any) -> str:
    """A *source-content* identity for the durable run (never derived evidence).

    Binds the durable run to the drawing *bytes* (each page's source-file SHA-256),
    not to the derived evidence state. Materializing validated model observations
    changes ``EvidenceSnapshot.fingerprint()`` (it includes every envelope), but it
    does not change the source content; the durable plan must therefore stay stable
    across that enrichment. A genuinely changed source file, by contrast, changes
    this id and fails closed (``V2DurableRun.plan`` rejects a changed snapshot).
    """
    return stable_hash(
        "v2-dev-source-snapshot",
        str(getattr(snapshot, "snapshot_version", "") or ""),
        *(
            f"{page}={sha}"
            for page, sha in sorted(
                getattr(snapshot, "page_source_fingerprints", ()) or ()
            )
        ),
    )


def skill_version_fingerprint() -> str:
    """A fingerprint over every shipped skill's ``(skill_id, skill_version)``.

    A behavioural change to a skill must bump its ``skill_version`` (AGENTS.md). The
    durable run identity must therefore cover the skill-version set: a bump changes
    this fingerprint, so a resume is refused (fail closed) instead of silently
    inserting a parallel requirement row and orphaning the committed result whose
    key embedded the old version.
    """
    return stable_hash(
        "v2-skill-versions",
        *sorted(
            f"{skill.skill_id}={skill.skill_version}"
            for skill in default_registry().skills()
        ),
    )


def dev_plan_digest(run_id: str) -> str:
    """The durable *run-scoped* plan identity for the V2 DEV runtime.

    Scoped to the run and to the *version identities* (lifecycle plan-scheme
    version, orchestrator version, specialist-planner version), not to the
    transient evidence state, so routing in new requirements from materialized
    evidence is read as *enrichment*, not as a "replan" that would orphan committed
    results. An **incompatible version** (a behavioural planner or orchestrator
    change) changes this digest and therefore fails a resume closed, exactly as the
    durable guard requires. Adding a requirement never replaces a committed row, so
    committed provider results (keyed by their own request fingerprint) and
    requirement results (keyed by their stable id) are never orphaned, and a changed
    *source* is still caught by :func:`source_snapshot_id`.
    """
    # The deterministic *native evidence base* is part of the plan identity: the
    # extractor and the projection adapter are what the plan was derived from, so a
    # changed evidence base must fail a resume closed rather than reuse evidence
    # produced under the older extractor. (These versions are the operative resume
    # guard; ``bim_engine/constants.py`` is under the frozen Phase 5H integrity
    # guard and is therefore not used as the version lever.)
    from .native_evidence import NATIVE_EVIDENCE_ADAPTER_VERSION
    from .skill_dimension import NATIVE_DIMENSION_EXTRACTOR_VERSION

    return stable_hash(
        "v2-dev-plan",
        V2_DEV_PLAN_IDENTITY_VERSION,
        ORCHESTRATOR_VERSION,
        SPECIALIST_PLANNER_VERSION,
        skill_version_fingerprint(),
        NATIVE_DIMENSION_EXTRACTOR_VERSION,
        NATIVE_EVIDENCE_ADAPTER_VERSION,
        run_id,
    )


def _page_source_identifiers(collection: Any) -> dict[str, str]:
    """``{page_uid: drawing identifier}`` from the canonical collection projection."""
    out: dict[str, str] = {}
    for drawing in getattr(collection, "drawings", ()) or ():
        identity = getattr(drawing, "identity", None)
        identifier = getattr(identity, "full_identifier", None) if identity else None
        if identifier:
            out[str(drawing.page_uid)] = str(identifier)
    return out


def _finding_to_dict(finding: Any) -> dict[str, Any]:
    if hasattr(finding, "to_dict"):
        return dict(finding.to_dict())
    return dict(finding)


def _findings_from_execution(execution: Any) -> tuple[Any, ...]:
    """Normalise the execution's candidates into human-reviewable findings.

    Uses the same production-defined projection the qualification harness uses
    (``v2_qualification.finding_from_comparison``), so an integrated DEV pass and
    the A/B harness report the same findings for the same evidence.
    """
    from .v2_qualification import finding_from_comparison

    findings: list[Any] = []
    for candidate in execution.synthesis.candidates:
        comparison = (candidate.payload or {}).get("comparison") or {}
        if not comparison:
            continue
        findings.append(
            finding_from_comparison(
                comparison,
                severity=candidate.severity,
                evidence_class=candidate.evidence_class,
                skill_ids=candidate.supporting_skill_ids,
            )
        )
    return tuple(findings)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class V2DevReport:
    """The honest, execution-vs-coverage report of one DEV runtime pass."""

    run_id: str
    dev_version: str
    lifecycle_version: str
    snapshot_id: str
    plan_digest: str
    #: Pure execution signal (``completed``/``insufficient``/``error``/``cancelled``).
    execution_status: str
    #: Coverage-derived engineering completeness (never from ``execution_status``).
    engineering_complete: bool
    suspended: bool
    coverage: tuple[Mapping[str, Any], ...]
    open_questions: tuple[Mapping[str, Any], ...]
    necessary_follow_ups: int
    unnecessary_follow_ups: int
    required_regions: int
    rendered_regions: int
    unrenderable_regions: tuple[str, ...]
    provider_requests: int
    provider_outcomes: Mapping[str, int]
    provider_telemetry: Mapping[str, Any]
    #: True only when the pass dispatched against a live (external) provider under
    #: an explicit, content-bound pilot authorization; False for the mock/reuse.
    provider_live: bool = False
    #: External requests actually attempted in this pass (0 for the mock/reuse).
    live_requests: int = 0
    #: Measured provider usage (tokens/images) aggregated over this pass's
    #: outcomes, plus the actual external request count and content-reuse count.
    #: Empty for the mock/reuse path. Never contains a confidential payload.
    provider_usage: Mapping[str, Any] = field(default_factory=dict)
    #: A *conservative* (peak, all-cache-miss) upper-bound cost estimate in USD for
    #: the measured usage, or ``None`` when no priced usage was measured. This is
    #: reported, never enforced as a project cap (production cost policy).
    estimated_cost_usd: float | None = None
    durable_counts: Mapping[str, int] = field(default_factory=dict)
    content_fingerprint: str = ""
    timings_ms: Mapping[str, float] = field(default_factory=dict)
    candidates: int = 0
    contradictions: int = 0
    #: The canonical visual-evidence materialization of this pass (idempotent).
    #: ``materialized`` is True only when this pass inserted at least one *new*
    #: canonical observation; a replay is reported as deduplicated, not new.
    materialization: Mapping[str, Any] = field(default_factory=dict)
    #: True when the canonical evidence materialized in this pass was consumed by a
    #: re-derived deterministic specialist synthesis (coverage/questions recomputed
    #: from the enriched evidence rather than the pre-materialization plan).
    reassessed: bool = False
    #: Necessary follow-ups *remaining after* materialization (from the enriched
    #: synthesis). ``necessary_follow_ups`` above is the pass's own pre-materialization
    #: dispatch decision; this field is the honest post-enrichment remainder, so the
    #: two are never conflated.
    remaining_necessary_follow_ups: int = 0
    #: Human-reviewable findings (advisory), normalised across engines so the
    #: integrated DEV path can be measured against planted ground truth.
    findings: tuple[Any, ...] = ()
    #: Phase 9 (per-question coverage): the explicit per-question accounting, so a
    #: consumer can see *which* engineering question is unresolved and why, not only
    #: that a page is "partial".
    question_coverage: Mapping[str, Any] = field(default_factory=dict)
    #: Deterministic per-stage pipeline diagnostics (observation received ->
    #: coordinate/localization -> value/unit -> element binding -> comparison-ready
    #: -> finding -> human verification). Distinguishes "the model returned a value"
    #: from "the value was bound to an element"; no confidential payloads.
    pipeline_diagnostics: Mapping[str, Any] = field(default_factory=dict)
    #: The persisted ``visual_findings`` materialization of this pass's candidates
    #: (only when ``persist_findings`` was requested). ``inserted`` counts *new*
    #: shipped findings rows; a replay refreshes existing rows and inserts nothing.
    persisted_findings: Mapping[str, Any] = field(default_factory=dict)
    #: Durable cross-drawing comparison persistence for this pass (inserted,
    #: deduplicated and the honest pair/outcome summary).
    comparisons: Mapping[str, Any] = field(default_factory=dict)
    #: Complete durable question-ledger counts (not the bounded event preview).
    questions_total: int = 0
    #: Stage 4C-1 operational truth. ``paused`` is a cooperative operator state,
    #: never an engineering outcome; ``run_status`` is the persisted durable status
    #: after this pass settled. ``outstanding_tasks`` counts every non-terminal
    #: durable task (including uncertain external requests).
    paused: bool = False
    run_status: str = ""
    outstanding_tasks: int = 0
    provider_uncertain: int = 0
    #: Requirements whose committed deterministic result was reused instead of
    #: re-executed (Stage 4C-1 resume). Telemetry only; never changes content.
    reused_results: int = 0
    #: Stage 4C-2 execution telemetry: the explicitly configured provider-dispatch
    #: worker count (1 = sequential) and its contract version.  This never changes
    #: the plan, request identity, evidence or finding fingerprint.
    worker_pilot: int = 1
    worker_pilot_version: str = ""

    @property
    def partial_coverage(self) -> bool:
        """True when any coverage scope is not complete (work left unresolved)."""
        return any(
            str(c.get("completeness")) not in ("complete",) for c in self.coverage
        )

    def to_dict(self) -> dict[str, Any]:
        """A JSON-serialisable view for the bridge/UI.

        ``execution_status`` and ``engineering_complete`` are deliberately both
        present and distinct: a technically completed execution must never be
        presented as a completed engineering review while a mandatory question is
        open.
        """
        return {
            "run_id": self.run_id,
            "dev_version": self.dev_version,
            "lifecycle_version": self.lifecycle_version,
            "snapshot_id": self.snapshot_id,
            "plan_digest": self.plan_digest,
            "execution_status": self.execution_status,
            "engineering_complete": self.engineering_complete,
            "partial_coverage": self.partial_coverage,
            "suspended": self.suspended,
            "coverage": [dict(c) for c in self.coverage],
            "open_questions": [dict(q) for q in self.open_questions],
            "necessary_follow_ups": self.necessary_follow_ups,
            "unnecessary_follow_ups": self.unnecessary_follow_ups,
            "required_regions": self.required_regions,
            "rendered_regions": self.rendered_regions,
            "unrenderable_regions": list(self.unrenderable_regions),
            "provider_requests": self.provider_requests,
            "provider_outcomes": dict(self.provider_outcomes),
            "provider_telemetry": dict(self.provider_telemetry),
            "provider_live": self.provider_live,
            "live_requests": self.live_requests,
            "provider_usage": dict(self.provider_usage),
            "estimated_cost_usd": self.estimated_cost_usd,
            "durable_counts": dict(self.durable_counts),
            "content_fingerprint": self.content_fingerprint,
            "timings_ms": dict(self.timings_ms),
            "candidates": self.candidates,
            "contradictions": self.contradictions,
            "materialization": dict(self.materialization),
            "reassessed": self.reassessed,
            "remaining_necessary_follow_ups": self.remaining_necessary_follow_ups,
            "findings": [_finding_to_dict(f) for f in self.findings],
            "question_coverage": dict(self.question_coverage),
            "pipeline_diagnostics": dict(self.pipeline_diagnostics),
            "persisted_findings": dict(self.persisted_findings),
            "comparisons": dict(self.comparisons),
            "questions_total": int(self.questions_total),
            "paused": bool(self.paused),
            "status": str(self.run_status or self.execution_status),
            "run_status": str(self.run_status or self.execution_status),
            "outstanding_tasks": int(self.outstanding_tasks),
            "provider_uncertain": int(self.provider_uncertain),
            "reused_results": int(self.reused_results),
            "worker_pilot": int(self.worker_pilot),
            "worker_pilot_version": str(self.worker_pilot_version),
        }


# ---------------------------------------------------------------------------
# Durable requirement adapter
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _DurableRequirement:
    """A requirement identity for the durable ledger.

    The durable key is the planner's ``dedupe_key`` (the identity the execution
    actually merges work under), so two requirements that share a
    ``requirement_id`` but differ in skill/scope can never collide in the ledger
    and silently drop work.
    """

    requirement_id: str
    skill_id: str | None
    skill_version: str | None
    # The review contract reads the durable scope/page identity to distinguish
    # planned page-scope work from planned relationship-scope pairs. Omitting
    # these fields made every relationship row persist as NULL scope and forced
    # the contract into its legacy "derive pairs from comparison rows" fallback.
    scope: str | None = None
    page_uid: str | None = None
    target_page_uid: str | None = None


def _dedupe_key(req: Any) -> str:
    return req.dedupe_key() if hasattr(req, "dedupe_key") else str(req.requirement_id)


def _plan_durable(durable: V2DurableRun, plan: Any, snapshot: Any) -> int:
    """Persist the plan's requirements under the run-scoped durable identity.

    The durable ``plan_digest``/``snapshot_id`` are deliberately *source- and
    run-scoped* (see :func:`dev_plan_digest` / :func:`source_snapshot_id`), not the
    transient evidence-state fingerprint: materializing validated model
    observations enriches the canonical evidence (and grows the requirement set)
    without being a source change or a replan, while a changed source file still
    fails closed. The persisted requirement rows remain keyed by their stable
    requirement id, so enrichment never orphans committed work.
    """
    waves = dependency_waves(plan.requirements, plan.dependencies)
    by_key = {_dedupe_key(r): r for r in plan.requirements}
    entries: list[tuple[int, _DurableRequirement]] = []
    for wave in waves:
        for key in wave.requirement_keys:
            req = by_key[key]
            entries.append(
                (
                    int(wave.index),
                    _DurableRequirement(
                        requirement_id=_dedupe_key(req),
                        skill_id=req.skill_id,
                        skill_version=req.skill_version,
                        scope=getattr(req, "scope", None),
                        page_uid=getattr(req, "page_uid", None),
                        target_page_uid=getattr(req, "target_page_uid", None),
                    ),
                )
            )
    return durable.plan(
        plan_digest=dev_plan_digest(plan.run_id),
        snapshot_id=source_snapshot_id(snapshot),
        orchestrator_version=ORCHESTRATOR_VERSION,
        requirements=entries,
    )


def _mirror_results(
    durable: V2DurableRun, plan: Any, execution: Any
) -> dict[str, int]:
    """Persist every requirement's result in the durable ledger (idempotent).

    The orchestrator returns results in sorted ``dedupe_key`` order (a documented
    aggregation guarantee); this maps each back onto the durable task identity.
    Commit is exactly-once: re-running a pass over an unchanged execution commits
    nothing new and returns the same fingerprints. A result that did not
    *complete* is recorded as unfinished (failed/blocked/deferred), never as a
    completed result, so coverage cannot claim work that did not run.
    """
    keys = sorted(_dedupe_key(r) for r in plan.requirements)
    if len(set(keys)) != len(keys):
        raise V2DevError(
            "duplicate requirement dedupe keys in the plan; refusing to mirror"
        )
    results = list(execution.results)
    if len(keys) != len(results):
        raise V2DevError(
            "orchestrator result count does not match the plan requirement count "
            f"({len(results)} != {len(keys)}); refusing to mirror"
        )
    committed = 0
    plan_fingerprint = plan.fingerprint()
    contradictions_by_key = getattr(execution, "contradictions_by_key", {}) or {}
    for key, result in zip(keys, results):
        claim = durable.claim(key)
        if claim is None:
            continue  # already completed / terminal: idempotent no-op
        status = str(getattr(result, "status", ""))
        error = str(getattr(result, "error", "") or "")
        if status == STATUS_COMPLETED or (status == STATUS_SKIPPED and not result.skill_id):
            durable.commit(
                key,
                {
                    "requirement_key": key,
                    "status": status,
                    "skill_id": str(getattr(result, "skill_id", "") or ""),
                    "skill_version": str(getattr(result, "skill_version", "") or ""),
                    "evidence_refs": list(getattr(result, "evidence_refs", ()) or ()),
                    "candidate_count": len(getattr(result, "candidates", ()) or ()),
                    "detail": dict(getattr(result, "detail", {}) or {}),
                    # Stage 4C-1: the full deterministic result and the exact plan/
                    # evidence identity it was produced under. A resume may reuse
                    # it (without re-execution) only when the live plan fingerprint
                    # still matches, so enriched evidence is always re-derived.
                    "plan_fingerprint": plan_fingerprint,
                    "result": result.to_dict(),
                    "contradictions": [
                        dict(c) for c in (contradictions_by_key.get(key) or ())
                    ],
                },
            )
            committed += 1
        elif status == STATUS_ERROR:
            durable.mark_failed(key, error or "analysis failed")
        elif status == STATUS_BLOCKED:
            durable.mark_blocked(key, error or "blocked by a dependency")
        elif status == STATUS_CANCELLED:
            # Cooperative cancellation is not a failure: leave the task
            # re-queueable so a Stop/Resume can continue it (never commit it).
            durable._set_state(key, STATE_PENDING)
        else:  # insufficient / skipped analysis: needs more evidence, not a failure
            durable.defer(key, error or "insufficient evidence for this requirement")
    return {"mirrored": committed}


# ---------------------------------------------------------------------------
# Region rendering (reuse the shipped renderer)
# ---------------------------------------------------------------------------


def _render_regions(
    db: Database,
    config: Any,
    run_id: str,
    page_uids: Sequence[str],
    *,
    dpi: float = 120.0,
    max_pixels: int = 6_000_000,
    cancel_event: threading.Event | None = None,
) -> tuple[
    dict[str, tuple[ImageInput, ...]],
    dict[str, ValidationContext],
    dict[str, str],
]:
    """Render each requested page as a real image (real renderer, no network).

    Reuses the shipped :class:`~bim_engine.visual_controller.VisualController`
    page-metadata and rendering path so the DEV runtime sends exactly the kind of
    image the production visual step would.

    Cooperative cancellation is honoured *during* rendering: once ``cancel_event``
    is set, no further page is rendered and the partial result is returned (the
    caller then skips dispatch).

    Returns ``(images_by_page, contexts_by_page, failed_pages)``. The
    ``ValidationContext`` for a page carries the render that was actually sent
    (so the model's pixel coordinates can be mapped back to source through the
    provider-normalized transform), the render regime, and the page's native
    extracted text (untrusted corroboration only). Without the render, a valid
    reading with coordinates could not be mapped and would be rejected — the
    adapter defect the first live pilot exposed alongside the missing schema.

    A page whose source cannot be rendered is returned in ``failed_pages`` (with
    the reason) rather than aborting the pass: the region stays a *visible*
    necessary inspection and coverage stays partial, which is the honest outcome. A
    page with no source binding at all is a hard error (the run's evidence is
    inconsistent).
    """
    if not page_uids:
        return {}, {}, {}
    from .visual_controller import VisualController

    vision_config = VisionConfig(
        provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=False,
        dpi=dpi, max_pixels=max_pixels,
    )
    controller = VisualController(db, config, vision_config=vision_config, provider=None)
    run = db.get_run(run_id)
    if run is None:
        raise V2DevError(f"run not found: {run_id!r}")
    page_meta = controller._page_meta(run_id)
    # Identifier evidence must be validated against the run's real identities and
    # the page's printed references, exactly as the shipped V1 path does
    # (``visual_controller._execute_claimed``): a claimed identifier then gets the
    # same corroboration/quarantine treatment instead of being unreviewed because
    # the context was empty.
    known_ids = controller._known_identifiers(run_id)
    out: dict[str, tuple[ImageInput, ...]] = {}
    contexts: dict[str, ValidationContext] = {}
    failed: dict[str, str] = {}
    for page_uid in sorted(set(page_uids)):
        if cancel_event is not None and cancel_event.is_set():
            break  # cooperative cancel: render no further page
        meta = page_meta.get(page_uid)
        if meta is None:
            raise V2DevError(
                f"page {page_uid!r} has no source binding; cannot render a region"
            )
        try:
            image = controller._render_full(run, page_meta, page_uid, _RENDER_KIND)
        except Exception as exc:  # noqa: BLE001 - surfaced, never hidden
            failed[page_uid] = f"{type(exc).__name__}: {exc}"
            continue
        out[page_uid] = (
            ImageInput(
                media_type="image/png",
                data=image.image_bytes,
                label=image.render_kind,
                page_uid=page_uid,
                approximate=image.approximate,
            ),
        )
        contexts[page_uid] = ValidationContext(
            page_uid=page_uid,
            render=image,
            render_kind=image.render_kind,
            source_text=controller._page_source_text(page_uid),
            known_identifiers=set(known_ids),
            allowed_identifiers=controller._allowed_identifiers(run_id, page_uid),
            manifest_identifiers=set(known_ids),
        )
    return out, contexts, failed


def _escalation_descriptors(
    collection: Any, execution: Any, regions: Sequence[str]
) -> dict[str, tuple[str, float, float, str, float]]:
    """Eligible low-trust regions mapped to a source coordinate for a localized crop.

    A region is escalated only when its *authoritative* necessary question is a
    ``low_trust_observation`` whose subject resolves to a stored observation with a
    known source coordinate. Everything else falls back to the whole-page render,
    so escalation is justified by the evidence, never blanket-applied.

    The returned tuple adds the context bleed the crop should carry: a *dimension*
    reading is given the wider :data:`DIMENSION_CONTEXT_PT` so the surrounding grid
    geometry (the dimension line and its bounding axis labels) is included and the
    value can actually be bound to the element it measures; every other reading
    keeps the shipped default. The chosen context is part of the request identity.
    """
    q_by_id = {
        str(q.get("question_id")): q
        for q in (getattr(execution, "questions", ()) or ())
    }
    authoritative: dict[str, Any] = {}
    for f in getattr(execution, "follow_up", ()) or ():
        if getattr(f, "necessary", False):
            authoritative.setdefault(str(f.region_key), f)
    obs_by_key = {
        (d.page_uid, o.identity_key): o
        for d in getattr(collection, "drawings", ()) or ()
        for o in getattr(d, "observations", ()) or ()
    }
    wanted = set(regions)
    out: dict[str, tuple[str, float, float, str, float]] = {}
    for region, f in authoritative.items():
        if region not in wanted:
            continue
        q = q_by_id.get(str(f.question_id))
        if q is None:
            continue
        origin = str(q.get("origin") or "")
        page = str(q.get("page_uid") or "")
        if origin == "dimensions_not_comparable":
            # An unresolved-dimension question is a *reading* gap: escalate to a
            # genuinely localized crop only when the ambiguous annotations actually
            # carry a trustworthy, tight crop location. When they are spread across
            # the sheet no single crop is trustworthy, so no descriptor is produced
            # and the region falls back to the bounded, authorized whole-page
            # overview (the observation from which is never verified element
            # evidence).
            drawing = (
                collection.drawing(page) if page else None
            )
            centre = _dimension_region_descriptor(drawing)
            if centre is None:
                continue
            cx, cy = centre
            context_pt = context_pt_for_observation_type("dimension")
            out[region] = (
                page, float(cx), float(cy), "dimensions_not_comparable",
                float(context_pt),
            )
            continue
        if origin != "low_trust_observation":
            continue
        subject = str(q.get("subject_key") or "")
        obs = obs_by_key.get((page, subject))
        if obs is None or obs.pdf_x is None or obs.pdf_y is None:
            continue
        context_pt = context_pt_for_observation_type(
            getattr(obs, "observation_type", None)
        )
        out[region] = (
            page, float(obs.pdf_x), float(obs.pdf_y), subject, float(context_pt),
        )
    return out


def _dimension_region_descriptor(drawing: Any) -> tuple[float, float] | None:
    """A trustworthy localized crop centre for a page's ambiguous dimensions.

    Returns ``None`` (no crop -> whole-page overview fallback) unless the
    dimension annotations with a known source coordinate form one tight cluster:
    only a *specific, bounded* region is a trustworthy crop. The choice is
    deterministic (points are sorted, then single-linkage clustered) so the crop
    geometry — part of the provider request identity — is reproducible.
    """
    points = sorted(
        (float(d.pdf_x), float(d.pdf_y))
        for d in (getattr(drawing, "dimensions", ()) or ())
        if getattr(d, "pdf_x", None) is not None and getattr(d, "pdf_y", None) is not None
    )
    if not points:
        return None
    context_pt = context_pt_for_observation_type("dimension")
    clusters: list[list[tuple[float, float]]] = [[points[0]]]
    for x, y in points[1:]:
        joined = False
        for cluster in clusters:
            if any(
                abs(x - px) <= context_pt and abs(y - py) <= context_pt
                for px, py in cluster
            ):
                cluster.append((x, y))
                joined = True
                break
        if not joined:
            clusters.append([(x, y)])
    clusters.sort(key=lambda c: (-len(c), min(c)))
    best = clusters[0]
    xs = [p[0] for p in best]
    ys = [p[1] for p in best]
    if (max(xs) - min(xs)) > 2.0 * context_pt or (max(ys) - min(ys)) > 2.0 * context_pt:
        return None  # ambiguous annotations are spread: no trustworthy crop
    return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)


def _render_inspections(
    db: Database,
    config: Any,
    run_id: str,
    regions: Sequence[str],
    descriptors: Mapping[str, tuple[str, float, float, str, float]],
    *,
    page_by_region: Mapping[str, str],
    dpi: float = 120.0,
    crop_dpi: float = LOCALIZED_CROP_DPI,
    max_pixels: int = 6_000_000,
    cancel_event: threading.Event | None = None,
) -> tuple[
    dict[str, tuple[ImageInput, ...]],
    dict[str, ValidationContext],
    dict[str, str],
]:
    """Render one image per *region* (a localized crop when escalated, else a page).

    Reuses the shipped controller source-opening and metadata helpers. The
    ``ValidationContext`` for a crop carries the crop's own render so the model's
    pixel coordinates map back through the crop transform (which is genuinely
    localized). A region whose page cannot be opened stays a visible failure.

    ``dpi`` is the whole-page render resolution; ``crop_dpi`` (default
    :data:`~bim_engine.v2_localized_inspection.LOCALIZED_CROP_DPI`) is the
    legibility-driven localized-crop resolution (corrective action §2).
    """
    from .visual_controller import VisualController

    vision_config = VisionConfig(
        provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=False,
        dpi=dpi, max_pixels=max_pixels,
    )
    controller = VisualController(db, config, vision_config=vision_config, provider=None)
    run = db.get_run(run_id)
    if run is None:
        raise V2DevError(f"run not found: {run_id!r}")
    page_meta = controller._page_meta(run_id)
    known_ids = controller._known_identifiers(run_id)
    images: dict[str, tuple[ImageInput, ...]] = {}
    contexts: dict[str, ValidationContext] = {}
    failed: dict[str, str] = {}
    page_cache: dict[str, Any] = {}
    for region in sorted(set(regions)):
        if cancel_event is not None and cancel_event.is_set():
            break
        page_uid = str(page_by_region.get(region) or "")
        meta = page_meta.get(page_uid)
        if meta is None:
            failed[region] = f"page {page_uid!r} has no source binding"
            continue
        try:
            if region in descriptors:
                _, cx, cy, subject, context_pt = descriptors[region]
                # The crop's recorded reason must name the origin it actually
                # serves, so provenance is not mislabelled when the escalated
                # question is an unresolved *dimension* rather than a low-trust
                # observation.
                reason = (
                    "dimensions_not_comparable"
                    if subject == "dimensions_not_comparable"
                    else "low_trust_observation"
                )
                doc = controller._open_source(run, meta)
                try:
                    frame = open_page_frame(doc, meta["page_index"])
                    localized = plan_localized_region(
                        page_uid, reason=reason,
                        centre_pt=(cx, cy), bounds=frame.rect, subject_key=subject,
                        context_pt=context_pt,
                    )
                    if localized.is_whole_page:
                        # A crop equal to the page is NOT localized proof (e.g. a tiny
                        # page): render the honest page regime so a short label read
                        # from it is not falsely trusted.
                        image = controller._render_full(
                            run, page_meta, page_uid, _RENDER_KIND
                        )
                    else:
                        # ``open_page_frame`` restores the source rotation before
                        # returning, so the renderer captures the true rotation
                        # provenance on its own open without any local workaround.
                        image = render_localized_region(
                            doc, meta["page_index"], localized,
                            dpi=crop_dpi, max_pixels=max_pixels,
                        )
                finally:
                    doc.close()
            else:
                image = page_cache.get(page_uid)
                if image is None:
                    image = controller._render_full(run, page_meta, page_uid, _RENDER_KIND)
                    page_cache[page_uid] = image
        except Exception as exc:  # noqa: BLE001 - surfaced, never hidden
            failed[region] = f"{type(exc).__name__}: {exc}"
            continue
        images[region] = (
            ImageInput(
                media_type="image/png",
                data=image.image_bytes,
                label=image.render_kind,
                page_uid=page_uid,
                approximate=image.approximate,
            ),
        )
        contexts[region] = ValidationContext(
            page_uid=page_uid,
            render=image,
            render_kind=image.render_kind,
            source_text=controller._page_source_text(page_uid),
            known_identifiers=set(known_ids),
            allowed_identifiers=controller._allowed_identifiers(run_id, page_uid),
            manifest_identifiers=set(known_ids),
        )
    return images, contexts, failed


# ---------------------------------------------------------------------------
# Provider dispatch view
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _DispatchView:
    """A read-only execution view limited to regions that can actually be read.

    Regions with no renderable page remain visible in the *report* (and keep
    coverage partial) but are not dispatched, so dispatch can never silently read
    under a missing region image.
    """

    questions: tuple[Mapping[str, Any], ...]
    follow_up: tuple[Any, ...]
    snapshot_id: str


def _dispatch_view(execution: Any, dispatchable_regions: set[str]) -> _DispatchView:
    follow_up = tuple(
        f for f in (getattr(execution, "follow_up", ()) or ())
        if str(getattr(f, "region_key", "")) in dispatchable_regions
    )
    return _DispatchView(
        questions=tuple(getattr(execution, "questions", ()) or ()),
        follow_up=follow_up,
        snapshot_id=str(getattr(execution, "snapshot_id", "") or ""),
    )


def _page_by_region(execution: Any) -> dict[str, str]:
    page_by_question = {
        str(q.get("question_id")): q.get("page_uid")
        for q in (getattr(execution, "questions", ()) or ())
    }
    out: dict[str, str] = {}
    for f in (getattr(execution, "follow_up", ()) or ()):
        if not getattr(f, "necessary", False):
            continue
        page = page_by_question.get(str(getattr(f, "question_id", "")))
        if page:
            out[str(getattr(f, "region_key", ""))] = str(page)
    return out


# ---------------------------------------------------------------------------
# The integrated DEV runtime
# ---------------------------------------------------------------------------


def plan_dev_durable(durable: V2DurableRun, plan: Any, snapshot: Any) -> int:
    """Public, single-sourced durable-plan persistence for the DEV runtime.

    Other DEV tooling (e.g. the crash/restart helper) must persist the *same*
    run-scoped, source-bound plan identity as the runtime, so the fail-closed
    durable guard cannot misfire on a restart. This is the one public entry point
    for that identity; it simply delegates to the runtime's planner.
    """
    return _plan_durable(durable, plan, snapshot)


def _consume_materialized_evidence(
    db: Database,
    run_id: str,
    durable: V2DurableRun,
    visual_run_id: str,
    *,
    max_workers: int,
    cancel_event: threading.Event | None,
    prior_rounds: Sequence[Any],
    prior_region_keys: Sequence[str],
    prior_evidence_keys: Sequence[str] | None,
    localized_escalation: bool = False,
) -> tuple[Any, Any, Any, Any, Any]:
    """Re-derive the deterministic synthesis over the *enriched* evidence.

    After validated model observations are materialized, the canonical collection
    changes, so the pre-materialization plan's availability/coverage/questions are
    stale. This rebuilds the collection/graph/plan/snapshot from the enriched
    canonical evidence, persists any newly-justified requirements (idempotent under
    the source-bound, run-scoped durable identity), re-queues requirements that were
    deferred for the missing evidence that has now been supplied, and re-executes
    the deterministic specialists (no provider dispatch). Returns the enriched
    ``(collection, graph, plan, snapshot, execution)``.
    """
    collection = build_collection_model(db, run_id, visual_run_id=visual_run_id)
    graph = build_cross_drawing_graph(db, run_id)
    additional_pair_subjects = shared_section_annotation_pair_subjects(
        db, run_id, collection, graph=graph
    )
    connected_pairs = comparison_connected_pairs(
        db, run_id, collection, graph=graph
    )
    plan = plan_specialist_work(
        db, run_id, collection=collection, graph=graph,
        additional_pair_subjects=additional_pair_subjects,
    )
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    _plan_durable(durable, plan, snapshot)
    durable.reopen_deferred(tuple(_dedupe_key(r) for r in plan.requirements))
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=max_workers, cancel_event=cancel_event,
        prior_rounds=prior_rounds, prior_region_keys=prior_region_keys,
        prior_evidence_keys=prior_evidence_keys,
        localized_escalation=localized_escalation,
        connected_pairs=connected_pairs,
    )
    _mirror_results(durable, plan, execution)
    return collection, graph, plan, snapshot, execution


def run_v2_dev_analysis(
    db: Database,
    config: Any,
    run_id: str,
    *,
    provider: Any = None,
    max_workers: int = 1,
    cancel_event: threading.Event | None = None,
    env: Mapping[str, str] | None = None,
    render: bool = True,
    prior_region_keys: Sequence[str] = (),
    prior_evidence_keys: Sequence[str] | None = None,
    prior_rounds: Sequence[Any] = (),
    live_authorization: Any = None,
    dispatch_vision_config: Any = None,
    diagnostic_capture: Any = None,
    localized_escalation: bool = False,
    persist_findings: bool = False,
    allow_whole_page: bool = True,
    resume: bool = False,
    worker_pilot: int = 1,
    worker_pilot_stress: bool = False,
) -> V2DevReport:
    """Run one complete V2 analysis pass on an already-ingested run.

    Steps (all reusing existing machinery):

    1. freeze the specialist plan and the immutable evidence snapshot;
    2. persist the plan's requirements in the durable ledger (additive opt-in);
    3. execute the deterministic orchestrator (bounded dependency waves);
    4. mirror the execution results into the durable ledger (exactly-once);
    5. render the *necessary* follow-up regions with the shipped renderer;
    6. dispatch them through the existing provider boundary (mock only), which
       checks canonical evidence first and persists every result durably;
    7. return an honest execution/coverage report.

    The optional ``prior_region_keys``/``prior_evidence_keys``/``prior_rounds``
    feed the orchestrator's existing follow-up-V3 and circuit-breaker controls, so
    a multi-round caller can prove that already-investigated regions are never
    re-authorized.

    ``live_authorization`` (a ``v2_live_pilot.LivePilotAuthorization``) is the
    **only** way a live provider can be admitted; when supplied it is verified
    against the run's exact ``pilot_content_fingerprint`` before any region is
    rendered or transmitted, so a mismatched or stale authorization fails closed.

    ``worker_pilot`` (Stage 4C-2) is an explicit, development-only bounded
    concurrent *provider dispatch* count.  The default ``1`` is the sequential
    path.  ``2`` and ``4`` are the authorized pilot counts and require
    ``BIM_V2_DEV=1`` plus an authorized synthetic data root; a higher count
    additionally requires ``worker_pilot_stress=True``.  It changes execution
    concurrency only: the plan, requests, evidence, findings and accounting
    remain identical.  The installed/normal analysis path never passes a value
    above ``1``.
    """
    try:
        report, _ = _run_pass(
            db, config, run_id, provider=provider, max_workers=max_workers,
            cancel_event=cancel_event, env=env, render=render,
            prior_region_keys=prior_region_keys, prior_evidence_keys=prior_evidence_keys,
            prior_rounds=prior_rounds, live_authorization=live_authorization,
            dispatch_vision_config=dispatch_vision_config,
            diagnostic_capture=diagnostic_capture,
            localized_escalation=localized_escalation,
            persist_findings=persist_findings,
            allow_whole_page=allow_whole_page,
            resume=resume,
            worker_pilot=worker_pilot,
            worker_pilot_stress=worker_pilot_stress,
        )
    except V2DurableError as exc:
        # A source/plan incompatibility or a paused/interrupted identity is an
        # explicit, actionable refusal — not a generic engine crash.
        raise V2DevError(str(exc)) from exc
    except V2DevError:
        # A truthful refusal (paused/stopped identity, unsafe control path) must
        # never relabel the durable run as failed.
        raise
    except Exception as exc:
        _mark_run_failed_quietly(db, run_id, exc)
        raise
    return report


def _mark_run_failed_quietly(db: Database, run_id: str, exc: BaseException) -> None:
    """Best-effort truthful failure state; never masks the original exception.

    A failed V2 pass must remain visibly failed after a restart. The durable
    ledger already records ``error``; this also appends the same terminal outcome
    to the run's analysis-mode record, which is what the read-only review
    contract projects into the UI and PDF. Without it the latest mode record was
    the initial selection (no execution status), so a failed run looked like it
    had never started and reported zero unresolved questions.
    """
    reason = f"{type(exc).__name__}: {exc}"
    try:
        durable = V2DurableRun(db, run_id)
        if durable._run_row() is not None:
            durable.mark_run_failed(reason)
        unresolved_mandatory = 0
        unresolved_advisory = 0
        total_questions = 0
        try:
            digest = durable._plan_digest()
            row = durable.db.conn.execute(
                "SELECT "
                "COALESCE(SUM(CASE WHEN status = 'open' AND advisory = 0 THEN 1 ELSE 0 END), 0) m, "
                "COALESCE(SUM(CASE WHEN status = 'open' AND advisory = 1 THEN 1 ELSE 0 END), 0) a, "
                "COUNT(*) n "
                "FROM v2_questions WHERE run_id = ? AND plan_digest = ?",
                (run_id, digest),
            ).fetchone()
            if row is not None:
                unresolved_mandatory = int(row["m"] or 0)
                unresolved_advisory = int(row["a"] or 0)
                total_questions = int(row["n"] or 0)
        except Exception:  # pragma: no cover - a missing ledger is still a failure
            pass
        from .v2_analysis_mode import (
            ANALYSIS_MODE_V2_ENGINEERING,
            record_analysis_mode,
        )

        record_analysis_mode(
            db,
            run_id,
            ANALYSIS_MODE_V2_ENGINEERING,
            extra={
                "execution_status": "failed",
                "failure_reason": reason[:1000],
                "engineering_complete": False,
                "partial_coverage": True,
                "unresolved_mandatory": unresolved_mandatory,
                "unresolved_advisory": unresolved_advisory,
                "declared_questions": total_questions,
                "open_questions": [],
                "provider_live": False,
                "live_requests": 0,
            },
        )
    except Exception:  # pragma: no cover - the original failure is authoritative
        pass


def run_v2_dev_rounds(
    db: Database,
    config: Any,
    run_id: str,
    *,
    provider: Any = None,
    max_rounds: int = 5,
    max_workers: int = 1,
    cancel_event: threading.Event | None = None,
    env: Mapping[str, str] | None = None,
    resume: bool = False,
    worker_pilot: int = 1,
    worker_pilot_stress: bool = False,
) -> list[V2DevReport]:
    """Run bounded, evidence-driven rounds and prove no follow-up amplification.

    Each round re-derives the plan with the regions *already investigated* passed
    as ``prior_region_keys``, so the orchestrator's follow-up-V3 policy never
    re-authorizes equivalent provider work. The loop stops as soon as a round
    authorizes no new necessary region (or the bounded ``max_rounds`` is reached),
    which is the SLN21 failure mode this control exists to prevent. No artificial
    per-page task ceiling is imposed: genuinely necessary reads are preserved.

    Cooperative cancellation is honoured between rounds: once ``cancel_event`` is
    set, no further round is started (a Stop is not ignored by a multi-round run).
    ``resume=True`` explicitly continues a paused/stopped durable run at the first
    round; without it, a stopped/paused run is refused (never silently reopened).
    """
    require_dev(env)
    reports: list[V2DevReport] = []
    investigated: list[str] = []
    prior_rounds: list[Any] = []
    durable = V2DurableRun(db, run_id)
    for round_index in range(max(1, int(max_rounds))):
        if cancel_event is not None and cancel_event.is_set():
            break
        # A run cancelled by an earlier pass is terminal: no further round may
        # reopen it or replan it. Returning the rounds actually performed is the
        # truthful result (typically an empty list), not an exception.
        if durable._run_status() == RUN_CANCELLED:
            break
        try:
            report, execution = _run_pass(
                db, config, run_id, provider=provider, max_workers=max_workers,
                cancel_event=cancel_event, env=env, render=True,
                prior_region_keys=investigated,
                prior_evidence_keys=None, prior_rounds=prior_rounds,
                # A multi-round continuation is an explicit continuation of the
                # same job; the caller opts in once. It is not a silent plain start.
                resume=bool(resume and round_index == 0),
                worker_pilot=worker_pilot,
                worker_pilot_stress=worker_pilot_stress,
            )
        except V2DevError:
            # A truthful refusal (paused/stopped identity, incompatible checkpoint)
            # must not relabel the durable run as failed.
            raise
        except Exception as exc:
            _mark_run_failed_quietly(db, run_id, exc)
            raise
        reports.append(report)
        new_regions = sorted(
            {
                str(f.region_key)
                for f in execution.follow_up
                if f.necessary and str(f.region_key) not in set(investigated)
            }
        )
        prior_rounds.append(execution.plan_round)
        investigated.extend(new_regions)
        if not new_regions:
            break
    return reports


def _run_pass(
    db: Database,
    config: Any,
    run_id: str,
    *,
    provider: Any,
    max_workers: int,
    cancel_event: threading.Event | None = None,
    env: Mapping[str, str] | None = None,
    render: bool = True,
    prior_region_keys: Sequence[str] = (),
    prior_evidence_keys: Sequence[str] | None = None,
    prior_rounds: Sequence[Any] = (),
    live_authorization: Any = None,
    dispatch_vision_config: Any = None,
    diagnostic_capture: Any = None,
    localized_escalation: bool = False,
    persist_findings: bool = False,
    allow_whole_page: bool = True,
    resume: bool = False,
    worker_pilot: int = 1,
    worker_pilot_stress: bool = False,
):
    """One full pass; returns ``(report, execution)`` for callers that need both."""
    require_runtime(env)
    # With a live authorization the project data root it binds may be used; without
    # one, production admits the canonical release root and development admits only
    # an authorized synthetic root.
    _authorize_run_targets(config, db, env, live_authorization=live_authorization)
    worker_pilot = validate_worker_pilot(
        worker_pilot,
        allow_stress=worker_pilot_stress,
        config=config,
        env=env,
    )
    if live_authorization is not None and provider is None:
        raise V2DevError(
            "a live-pilot authorization was supplied without a provider; refusing "
            "to run with an ambiguous dispatch path"
        )
    timings: dict[str, float] = {}

    # -- durable lifecycle gate (Stage 4C-1) --------------------------------
    # The control file is the same per-run cooperative channel the V1 visual pass
    # uses. A paused/stopped/interrupted run is never silently resumed by a plain
    # start: the operator must choose Resume explicitly.
    control = _analysis_control(config, run_id)
    durable = V2DurableRun(db, run_id)
    existing = durable._run_row()
    checkpoint: V2DurableCheckpoint | None = None
    if existing is not None:
        checkpoint = durable.checkpoint()
        if checkpoint.status == RUN_CANCELLED:
            raise V2DevError(
                f"run {run_id!r} was terminally cancelled; it cannot be resumed"
            )
        interrupted = checkpoint.status in (RUN_PAUSED, RUN_PAUSING, RUN_STOPPED)
        if not resume and (interrupted or checkpoint.status == RUN_RUNNING):
            reason = "paused/stopped" if interrupted else "already running or interrupted"
            raise V2DevError(
                f"run {run_id!r} is {reason}; choose Resume explicitly to continue the "
                "existing durable job instead of starting another pass"
            )

    t0 = time.perf_counter()
    # Pin the canonical model evidence explicitly when a prior pass already
    # materialized it, so an unrelated later visual run can never shadow it; on a
    # first pass there is nothing to pin (``None`` = the shipped auto-selection).
    materialized_vrid = existing_materialized_visual_run_id(db, run_id)
    collection = build_collection_model(db, run_id, visual_run_id=materialized_vrid)
    graph = build_cross_drawing_graph(db, run_id)
    additional_pair_subjects = shared_section_annotation_pair_subjects(
        db, run_id, collection, graph=graph
    )
    connected_pairs = comparison_connected_pairs(
        db, run_id, collection, graph=graph
    )
    plan = plan_specialist_work(
        db, run_id, collection=collection, graph=graph,
        additional_pair_subjects=additional_pair_subjects,
    )
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    timings["plan"] = (time.perf_counter() - t0) * 1000.0

    # Content-bound live-pilot authorization is verified against the *actual*
    # pinned evidence, before anything is rendered or transmitted. A stale or
    # mismatched authorization therefore fails closed and no external request can
    # be made under it (historical authorization is not consent for changed files).
    if live_authorization is not None:
        if not _authorization_binds_to_snapshot(live_authorization, snapshot):
            raise V2DevError(
                "the live authorization is not bound to this run's source content; "
                "refusing to render or dispatch any external request"
            )

        # The declared inspection regime is an invariant of the live path: the
        # authorized runtime executes exactly the regime the operator authorized, so
        # a caller cannot request localized crops under an overview-only
        # authorization (Phase 9 Gate-0 review, G0-4). An over-broad direct
        # ``localized_escalation`` therefore fails closed rather than silently
        # exceeding the authorization.
        declared_regime = bool(getattr(live_authorization, "localized_escalation", False))
        if localized_escalation and not declared_regime:
            raise V2DevError(
                "localized escalation was requested but the live-pilot authorization "
                "does not declare it; refusing to execute an unauthorized regime"
            )
        localized_escalation = declared_regime

    t0 = time.perf_counter()
    _plan_durable(durable, plan, snapshot)
    # Re-read the checkpoint after planning: the plan identity is now validated
    # against the live source (a changed source/plan fails closed inside
    # ``_plan_durable``). Resume is explicit; a plain pass reopens a finished run
    # for another evidence-driven pass.
    if resume:
        current = durable.checkpoint()
        durable.resume(current)
    else:
        durable.begin_execution()
    timings["durable_plan"] = (time.perf_counter() - t0) * 1000.0

    # A pause request observed before (or during) the deterministic phase stops
    # new work after the current in-flight task reaches its safe checkpoint. The
    # persisted state becomes `pausing` immediately, so the UI can reflect the
    # engine's truth while the pass settles.
    def pause_check(durable_override=None):
        return _pause_requested(control, durable_override or durable)

    coop = _CooperativeControl(cancel_event, pause_check)
    if pause_check():
        durable.mark_pausing()
    reuse = _committed_reuse(durable, plan)

    t0 = time.perf_counter()
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=max_workers, cancel_event=coop,
        prior_rounds=prior_rounds, prior_region_keys=prior_region_keys,
        prior_evidence_keys=prior_evidence_keys,
        localized_escalation=localized_escalation,
        reuse=reuse,
        connected_pairs=connected_pairs,
    )
    timings["orchestrate"] = (time.perf_counter() - t0) * 1000.0
    timings["reused_results"] = float(len(execution.reused_results))

    t0 = time.perf_counter()
    _mirror_results(durable, plan, execution)
    timings["durable_mirror"] = (time.perf_counter() - t0) * 1000.0

    necessary = tuple(f for f in execution.follow_up if f.necessary)
    unnecessary_count = sum(1 for f in execution.follow_up if not f.necessary)
    remaining_necessary = necessary
    unrenderable: tuple[str, ...] = ()
    provider_report: ProviderIntegrationReport | None = None
    rendered_regions = 0
    # Cooperative cancellation/pause is honoured before any perception work: a
    # stopped or paused pass must not render or dispatch. A pause observed during
    # the deterministic phase is persisted as `pausing` (settled later).
    paused = coop.pause_seen or pause_check()
    cancelled = cancel_event is not None and cancel_event.is_set()
    if paused and not cancelled:
        durable.mark_pausing()
    if provider is not None and necessary and render and not cancelled and not paused:
        page_by_region = _page_by_region(execution)
        # Phase 9 (A2): the provider request identity is bound to the *source
        # content* (the drawing bytes), never to the mutable derived evidence
        # state. ``source_snapshot_id`` is stable across canonical materialization,
        # so a crash inside the materialization window cannot change the request
        # fingerprint and force a duplicate paid dispatch.
        provider_source_digest = source_snapshot_id(snapshot)
        if dispatch_vision_config is not None:
            # The live-pilot path supplies the *real* provider configuration so the
            # dispatch-intent fingerprint reflects the actual provider/model/prompt
            # that will be used (and durable reuse keys on the same identity).
            vision_config = dispatch_vision_config
        else:
            vision_config = VisionConfig(
                provider=PROVIDER_SCRIPTED, model=provider.model, authorized=True,
            )
        # Phase 9 (localized escalation): when enabled, a necessary region whose
        # authoritative question is a low-trust observation with a known source
        # coordinate is escalated to a genuine bounded crop of that region (rather
        # than a whole-page overview), so the shipped validator can *trust* the
        # reading. The crop geometry is part of the provider request identity, so a
        # crop is never mistaken for an equivalent page read.
        descriptors: dict[str, tuple[str, float, float, str, float]] = {}
        region_digests: dict[str, str] = {}
        if localized_escalation:
            descriptors = _escalation_descriptors(
                collection, execution, tuple(page_by_region)
            )
            region_digests = {
                r: stable_hash(
                    "v2-localized-request", LOCALIZED_INSPECTION_VERSION,
                    d[0], round(d[1], 2), round(d[2], 2),
                    round(d[4], 2), MIN_CROP_PT,
                )
                for r, d in descriptors.items()
            }
        # A region whose identical request is already durably committed is reused
        # without consulting the renderer again (no re-render, no re-bill). The
        # request fingerprint is stable regardless of how the view is filtered.
        intents = plan_provider_dispatch(
            execution, vision_config, source_digest=provider_source_digest,
            region_digests=region_digests or None,
        ).plans
        committed_regions = {
            i.region_key for i in intents
            if durable.provider_result(i.request_fingerprint) is not None
        }
        to_render = sorted(
            r for r in page_by_region if r not in committed_regions
        )
        dispatchable: set[str] = set(committed_regions)
        images: dict[str, tuple[ImageInput, ...]] = {}
        bad: list[str] = []
        if localized_escalation:
            # When the authorization does not permit whole-page overview images, a
            # necessary region with no localized crop descriptor must NOT fall back
            # to a whole-page render: it is refused and left a visible, unresolved
            # region. The approved content is never widened by a fallback path.
            renderable = to_render
            if not allow_whole_page:
                descriptor_regions = set(descriptors)
                renderable = [r for r in to_render if r in descriptor_regions]
                bad.extend(r for r in to_render if r not in descriptor_regions)
            t0 = time.perf_counter()
            images, contexts, failed_regions = _render_inspections(
                db, config, run_id, renderable, descriptors,
                page_by_region=page_by_region, cancel_event=coop,
            )
            timings["render"] = (time.perf_counter() - t0) * 1000.0
            for region in renderable:
                if region in images:
                    dispatchable.add(region)
                elif region in failed_regions:
                    # The region could not be rendered: keep it a visible,
                    # unresolved necessary inspection (never silently dropped).
                    bad.append(region)
        else:
            # A whole-page overview regime. When the authorization does not permit
            # whole-page images, no region may be rendered here: every necessary
            # region is refused and left a visible, unresolved region.
            if not allow_whole_page:
                bad.extend(to_render)
                contexts: dict[str, Any] = {}
            else:
                required_pages = sorted({page_by_region[r] for r in to_render})
                t0 = time.perf_counter()
                images_by_page, contexts_by_page, failed_pages = _render_regions(
                    db, config, run_id, required_pages, cancel_event=coop
                )
                timings["render"] = (time.perf_counter() - t0) * 1000.0
                for region in to_render:
                    page = page_by_region[region]
                    if page in images_by_page:
                        images[region] = images_by_page[page]
                        dispatchable.add(region)
                    elif page in failed_pages:
                        bad.append(region)
                    # else: not rendered because the pass was cancelled mid-render; the
                    # region stays necessary and unresolved but is not a render failure.
                # Every dispatchable page has a real ValidationContext carrying the
                # render that was actually sent (coordinate mapping), the render regime,
                # and the page's native source text (untrusted corroboration only). A
                # committed region whose page was not re-rendered still needs a context,
                # but its result is reused without consulting the context.
                contexts = {
                    page: contexts_by_page.get(page, ValidationContext(page_uid=page))
                    for page in required_pages
                }
        unrenderable = tuple(sorted(bad))
        rendered_regions = len(images)
        view = _dispatch_view(execution, dispatchable)
        # A cancel that arrived *during* rendering must also stop the paid
        # dispatch: no region is read once the operator has stopped the pass.
        if coop.is_set():
            provider_report = None
        else:
            t0 = time.perf_counter()
            provider_report = dispatch_provider_requests(
                view, vision_config, provider=provider, durable=durable,
                contexts=contexts, images=images,
                page_by_region={r: page_by_region[r] for r in dispatchable},
                cancel_event=coop, live_authorization=live_authorization,
                diagnostic_capture=diagnostic_capture,
                source_digest=provider_source_digest,
                region_digests=region_digests or None,
                max_workers=worker_pilot,
                worker_gate_factory=(
                    coop.worker_gate if worker_pilot > 1 else None
                ),
            )
            timings["provider_dispatch"] = (time.perf_counter() - t0) * 1000.0

    # A pause that arrived during rendering or dispatch is now durable: settle it
    # before any further deterministic work. Already-committed provider results
    # are still routed into canonical evidence below (paid work is preserved), but
    # the reassessment pass is deferred to the resume.
    paused = paused or coop.pause_seen or pause_check()
    if paused and not cancelled:
        durable.mark_pausing()

    # -- canonical materialization + reassessment ----------------------------
    # Validated, *committed* model observations are routed into the canonical
    # evidence model (the shipped ``visual_observations`` store) and then consumed by
    # a re-derived deterministic synthesis. A pure replay (dedup) does not reassess:
    # the phase-1 plan already saw the materialized evidence pinned above.
    materialization: MaterializationReport | None = None
    if provider_report is not None and provider_report.outcomes:
        materialization = materialize_provider_outcomes(
            db, run_id, outcomes=provider_report.outcomes,
            source_identifiers=_page_source_identifiers(collection),
            source_fingerprints=dict(
                getattr(snapshot, "page_source_fingerprints", ()) or ()
            ),
            is_live=bool(provider_report.live),
        )
        if materialization.materialized and not paused:
            t0 = time.perf_counter()
            collection, graph, plan, snapshot, execution = _consume_materialized_evidence(
                db, run_id, durable, materialization.visual_run_id,
                max_workers=max_workers, cancel_event=coop,
                prior_rounds=prior_rounds,
                # The reassessment must be *identical* to the next independent pass
                # over the same canonical evidence (so a restart reproduces the same
                # content fingerprint). The anti-amplification control is structural,
                # not passed in: a page whose read is now canonical carries an
                # observation, so its region is already "investigated" and no
                # equivalent follow-up is re-authorized.
                prior_region_keys=prior_region_keys,
                prior_evidence_keys=prior_evidence_keys,
                localized_escalation=localized_escalation,
            )
            timings["reassess"] = (time.perf_counter() - t0) * 1000.0
            remaining_necessary = tuple(
                f for f in execution.follow_up if f.necessary
            )

    run_findings = _findings_from_execution(execution)

    # Persist every performed pair comparison, including equal and refused
    # outcomes. This is the durable evidence the review contract and PDF report
    # consume; it is idempotent by the deterministic comparison key.
    comparison_persist = persist_dimension_comparisons(
        db, run_id, execution,
        visual_run_id=(
            materialization.visual_run_id
            if materialization is not None and materialization.materialized
            else None
        ),
    )
    # Persist the COMPLETE question set. The run event may carry a bounded preview,
    # but the canonical list must be retrievable in full.
    durable.persist_questions(execution.questions)

    # Route the synthesis candidates into the *existing* persisted findings
    # contract (the shipped ``visual_findings`` table), so the review contract,
    # the report and the desktop results view can display them. Off unless the
    # integrated path asks for it; a pure replay refreshes rows and inserts none.
    persisted_findings: FindingMaterializationReport | None = None
    if persist_findings:
        from .constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION

        model_name = getattr(dispatch_vision_config, "model", None) or (
            getattr(provider, "model", None) if provider is not None else None
        )
        persisted_findings = materialize_candidate_findings(
            db, run_id, execution.synthesis.candidates,
            provider=(getattr(provider, "kind", None) if provider is not None else None),
            model=model_name,
            prompt_version=PROMPT_VERSION,
            response_schema_version=VISUAL_SCHEMA_VERSION,
            is_live=bool(provider_report.live) if provider_report is not None else False,
        )
    try:
        from .skill_dimension import detect_default_unit as _detect_default_unit
        from .v2_pipeline_diagnostics import pipeline_diagnostics as _pipeline_diagnostics

        diagnostics = _pipeline_diagnostics(
            collection, run_findings,
            default_unit=_detect_default_unit(db, run_id),
            follow_ups=execution.follow_up,
        )
    except Exception:  # pragma: no cover - diagnostics must never break a run
        diagnostics = {}
    usage_model = getattr(dispatch_vision_config, "model", None) or (
        getattr(provider, "model", None) if provider is not None else None
    )
    provider_usage, estimated_cost_usd = _provider_usage_and_cost(
        provider_report, usage_model
    )
    provider_counts = durable.provider_task_counts()
    uncertain_count = int(provider_counts.get(STATE_UNCERTAIN, 0))
    # Settle the operational state *before* writing the report/terminal status:
    # a pause is persisted only after the deterministic and provider work has
    # reached its safe checkpoint. A late request (work already complete) is
    # consumed without relabelling a finished engineering result as paused.
    settled_paused = bool(paused and not cancelled)
    if settled_paused:
        durable.mark_paused()
        if control is not None:
            control.clear()
    elif control is not None and control.requested_action() == "pause":
        control.clear()
    engineering_complete = bool(
        execution.engineering_complete()
        and not settled_paused
        and uncertain_count == 0
    )
    terminal = durable.finish_execution(
        execution_status=("paused" if settled_paused else execution.status),
        engineering_complete=engineering_complete,
    )
    report = V2DevReport(
        run_id=run_id,
        dev_version=V2_DEV_RUNTIME_VERSION,
        lifecycle_version=durable.lifecycle_version,
        snapshot_id=execution.snapshot_id,
        plan_digest=execution.plan_digest,
        execution_status=("paused" if settled_paused else execution.status),
        engineering_complete=engineering_complete,
        suspended=bool(execution.suspended) and not settled_paused,
        coverage=tuple(c.to_dict() for c in execution.coverage),
        open_questions=tuple(
            {
                "question_id": str(q.get("question_id")),
                "origin": str(q.get("origin")),
                "status": str(q.get("status")),
                "page_uid": q.get("page_uid"),
                "statement": str(q.get("statement") or ""),
            }
            for q in execution.questions
            if q.get("status") == "open"
        ),
        necessary_follow_ups=len(necessary),
        unnecessary_follow_ups=unnecessary_count,
        required_regions=len(necessary),
        rendered_regions=rendered_regions,
        unrenderable_regions=unrenderable,
        provider_requests=(
            provider_report.provider_requests if provider_report is not None else 0
        ),
        provider_outcomes=_provider_outcome_counts(provider_report),
        # Only the instrumented *mock* exposes a ``telemetry`` property; a live
        # provider does not. Read it defensively so a live dispatch (whose real
        # telemetry lives in the durable outcomes/usage) can never crash the
        # report construction after a paid external request.
        provider_telemetry=(
            getattr(provider, "telemetry", None) or {} if provider is not None else {}
        ),
        provider_live=bool(provider_report.live) if provider_report is not None else False,
        live_requests=(
            provider_report.live_requests if provider_report is not None else 0
        ),
        provider_usage=provider_usage,
        estimated_cost_usd=estimated_cost_usd,
        durable_counts=durable.task_counts(),
        content_fingerprint=execution.content_fingerprint(),
        timings_ms={k: round(v, 3) for k, v in timings.items()},
        candidates=len(execution.synthesis.candidates),
        contradictions=len(execution.contradictions),
        findings=run_findings,
        pipeline_diagnostics=diagnostics,
        persisted_findings=(
            persisted_findings.to_dict() if persisted_findings is not None else {}
        ),
        comparisons=comparison_persist,
        questions_total=len(durable.questions()),
        materialization=materialization.to_dict() if materialization else {},
        reassessed=bool(materialization and materialization.materialized and not paused),
        remaining_necessary_follow_ups=len(remaining_necessary),
        question_coverage=(
            execution.question_coverage.to_dict()
            if getattr(execution, "question_coverage", None)
            else {}
        ),
        paused=settled_paused,
        run_status=terminal,
        outstanding_tasks=int(durable.progress()["outstanding"]),
        provider_uncertain=uncertain_count,
        reused_results=len(execution.reused_results),
        worker_pilot=worker_pilot,
        worker_pilot_version=V2_WORKER_PILOT_VERSION,
    )
    return report, execution


def _provider_usage_and_cost(
    report: ProviderIntegrationReport | None, model: str | None
) -> tuple[dict[str, Any], float | None]:
    """Aggregate measured provider usage and a conservative cost estimate.

    Reads only the provider-reported token/image counts the pass actually
    observed; never estimates work that was not done. The cost is a peak,
    all-cache-miss upper bound (``deepseek.DeepSeekPricing``), so it can only
    over-estimate, never under-estimate. It is *reported*, not enforced: there is
    no arbitrary project spending cap.
    """
    if report is None or not report.outcomes or not report.live:
        # Offline/mock/reuse: there is no external usage to measure or price.
        return {}, None
    input_tokens = output_tokens = total_tokens = images = 0
    measured = 0
    measured_cost = 0.0
    measured_cost_seen = False
    for outcome in report.outcomes:
        # Only a genuinely new external request contributes measured usage. A
        # durable/content/canonical reuse outcome replays the *original* read's
        # usage mapping (``provider_called`` is False), so counting it here would
        # bill the first pass a second time.
        if not getattr(outcome, "provider_called", False):
            continue
        usage = outcome.usage or {}
        if not usage:
            continue
        measured += 1
        input_tokens += int(usage.get("input_tokens") or 0)
        output_tokens += int(usage.get("output_tokens") or 0)
        total_tokens += int(usage.get("total_tokens") or 0)
        images += int(usage.get("images") or 0)
        cost_estimate = usage.get("cost_estimate")
        if cost_estimate is not None:
            measured_cost += float(cost_estimate)
            measured_cost_seen = True
    aggregate: dict[str, Any] = {
        "measured_outcomes": measured,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "images": images,
        "external_requests": int(report.live_requests),
        "reused_content": int(report.reused_content),
        "reused_durable": int(report.reused_durable),
        "reused_canonical": int(report.reused_canonical),
    }
    if measured_cost_seen:
        # Provider-reported cost for the measured reads (actual cache-hit/miss and
        # request-time rates). Distinct from the *conservative* estimate below.
        aggregate["measured_cost_usd"] = round(measured_cost, 9)
    cost, basis = _conservative_cost(
        input_tokens, output_tokens, model, measured=bool(measured)
    )
    if basis is not None:
        aggregate["cost_basis"] = basis
    return aggregate, cost


def _conservative_cost(
    input_tokens: int, output_tokens: int, model: str | None, *, measured: bool
) -> tuple[float | None, dict[str, Any] | None]:
    """A peak, all-cache-miss upper-bound cost for measured token counts.

    ``measured`` mirrors the pre-existing single-pass semantics: a cost (and its
    ``cost_basis``) is produced when at least one external read was measured, even
    if the provider reported no token detail (the estimate is then ``0.0``, not
    ``None``). With nothing measured there is no priced usage, so both are ``None``.
    """
    if not measured:
        return None, None
    from .deepseek import pricing_for

    pricing = pricing_for(model)
    if pricing is None:
        return None, None
    rates = pricing.conservative_prices_per_1k()
    cost = round(
        input_tokens / 1000.0 * rates["pricing_input_per_1k"]
        + output_tokens / 1000.0 * rates["pricing_output_per_1k"],
        9,
    )
    return cost, {
        "pricing_input_per_1k": rates["pricing_input_per_1k"],
        "pricing_output_per_1k": rates["pricing_output_per_1k"],
        "currency": rates["currency"],
        "note": "peak, all-cache-miss upper bound; reported, not enforced",
    }


#: The numeric usage keys summed across passes (never the ``cost_basis`` mapping).
_USAGE_SUM_KEYS = (
    "measured_outcomes",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "images",
    "reused_content",
    "reused_durable",
    "reused_canonical",
)


def aggregate_run_accounting(
    reports: Sequence[Any],
    *,
    model: str | None = None,
    durable_accounting: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Whole-run provider accounting over *every* executed pass.

    A multi-pass live run (an overview pass followed by an evidence-driven
    localized escalation pass) reports usage per pass; the *final* pass alone is
    not the run. Summing the honest per-pass accounting keeps the run summary,
    the review contract and every downstream consumer in agreement:

    * ``live_requests`` / ``external_requests`` — genuinely new external requests
      summed over all executed passes; a durable/content/canonical reuse never
      contributes (the reuse shortcut is not a new billable request);
    * ``reused_durable``/``reused_content``/``reused_canonical`` — durable reuse
      counted separately, never as new external work;
    * measured ``input_tokens``/``output_tokens``/``total_tokens``/``images``
      summed over passes. A reused response replays the *original* read's usage
      mapping, but the per-pass measurement already excludes it
      (``provider_called``), so summing never bills the first pass twice;
    * ``measured_cost_usd`` — the provider-reported cost of the measured reads
      (the provider's own cache-hit/miss and request-time accounting);
    * ``estimated_cost_usd`` — a *recomputed*, conservative peak all-cache-miss
      upper bound over the summed tokens (reported, never enforced as a cap).

    When ``durable_accounting`` is supplied (the normal bridge path), the durable
    ledger is authoritative for the **cumulative run totals**. A reuse-only resume
    then reports the run's real requests/costs instead of resetting them to zero,
    while the current invocation's own activity remains available under
    ``invocation``. The two are never conflated.
    """
    passes = [r for r in reports if r is not None]
    invocation_live = any(bool(getattr(r, "provider_live", False)) for r in passes)
    invocation_live_requests = sum(
        int(getattr(r, "live_requests", 0) or 0) for r in passes
    )
    invocation_provider_requests = sum(
        int(getattr(r, "provider_requests", 0) or 0) for r in passes
    )
    outcomes: dict[str, int] = {}
    for r in passes:
        for status, count in (getattr(r, "provider_outcomes", {}) or {}).items():
            outcomes[str(status)] = outcomes.get(str(status), 0) + int(count or 0)

    invocation_usage: dict[str, Any] = {}
    invocation_measured: float | None = None
    invocation_estimated: float | None = None
    if invocation_live:
        totals: dict[str, int] = {key: 0 for key in _USAGE_SUM_KEYS}
        measured_cost = 0.0
        measured_cost_seen = False
        for r in passes:
            usage = getattr(r, "provider_usage", {}) or {}
            for key in _USAGE_SUM_KEYS:
                totals[key] += int(usage.get(key) or 0)
            pass_cost = usage.get("measured_cost_usd")
            if pass_cost is not None:
                measured_cost += float(pass_cost)
                measured_cost_seen = True
        invocation_usage = {
            "measured_outcomes": totals["measured_outcomes"],
            "input_tokens": totals["input_tokens"],
            "output_tokens": totals["output_tokens"],
            "total_tokens": totals["total_tokens"],
            "images": totals["images"],
            "external_requests": invocation_live_requests,
            "reused_content": totals["reused_content"],
            "reused_durable": totals["reused_durable"],
            "reused_canonical": totals["reused_canonical"],
        }
        if measured_cost_seen:
            invocation_measured = round(measured_cost, 9)
            invocation_usage["measured_cost_usd"] = invocation_measured
        cost, basis = _conservative_cost(
            totals["input_tokens"], totals["output_tokens"], model,
            measured=bool(totals["measured_outcomes"]),
        )
        if basis is not None:
            invocation_usage["cost_basis"] = basis
        invocation_estimated = cost

    if durable_accounting is not None:
        cumulative_requests = int(
            durable_accounting.get("external_requests") or 0
        )
        cumulative_live = int(
            durable_accounting.get("live_external_requests")
            if durable_accounting.get("live_external_requests") is not None
            else cumulative_requests
        )
        usage = {
            "measured_outcomes": int(
                durable_accounting.get("measured_outcomes") or 0
            ),
            "input_tokens": int(durable_accounting.get("input_tokens") or 0),
            "output_tokens": int(durable_accounting.get("output_tokens") or 0),
            "total_tokens": int(durable_accounting.get("total_tokens") or 0),
            "images": int(durable_accounting.get("images") or 0),
            "external_requests": cumulative_live,
            "mock_external_requests": int(
                durable_accounting.get("mock_external_requests") or 0
            ),
            "confirmed_responses": int(
                durable_accounting.get("confirmed_responses") or 0
            ),
            "confirmed_response_attempts": int(
                durable_accounting.get("confirmed_response_attempts") or 0
            ),
            "failed_attempts": int(durable_accounting.get("failed_attempts") or 0),
            "historical_failed_attempts": int(
                durable_accounting.get("historical_failed_attempts") or 0
            ),
            "uncertain_attempts": int(
                durable_accounting.get("uncertain_attempts") or 0
            ),
            "historical_uncertain_attempts": int(
                durable_accounting.get("historical_uncertain_attempts") or 0
            ),
            "not_dispatched_attempts": int(
                durable_accounting.get("not_dispatched_attempts") or 0
            ),
            "released_uncertain_attempts": int(
                durable_accounting.get("released_uncertain_attempts") or 0
            ),
            "unclassified_attempts": int(
                durable_accounting.get("unclassified_attempts") or 0
            ),
            "unresolved_possible_attempts": int(
                durable_accounting.get("unresolved_possible_attempts") or 0
            ),
            "unresolved_uncertain_requests": int(
                durable_accounting.get("unresolved_uncertain_requests") or 0
            ),
            "current_failed_requests": int(
                durable_accounting.get("current_failed_requests") or 0
            ),
            "current_completed_requests": int(
                durable_accounting.get("current_completed_requests") or 0
            ),
            "current_request_status": dict(
                durable_accounting.get("current_request_status") or {}
            ),
            "history_incomplete_rows": int(
                durable_accounting.get("history_incomplete_rows") or 0
            ),
            "history_truncated_rows": int(
                durable_accounting.get("history_truncated_rows") or 0
            ),
            "history_legacy_rows": int(
                durable_accounting.get("history_legacy_rows") or 0
            ),
            "history_limited": bool(durable_accounting.get("history_limited")),
            "cumulative_external_attempts": int(
                durable_accounting.get("cumulative_external_attempts")
                or cumulative_requests
            ),
            "reused_content": invocation_usage.get("reused_content", 0),
            "reused_durable": invocation_usage.get("reused_durable", 0),
            "reused_canonical": invocation_usage.get("reused_canonical", 0),
        }
        if durable_accounting.get("cost_basis") is not None:
            usage["cost_basis"] = dict(durable_accounting["cost_basis"])
        return {
            "passes": len(passes),
            "provider_live": bool(invocation_live or cumulative_live > 0),
            # ``live_requests`` keeps its established *current-invocation*
            # meaning. The cumulative run totals are explicit and separate.
            "live_requests": invocation_live_requests,
            "provider_requests": cumulative_requests,
            "cumulative_live_requests": cumulative_live,
            "cumulative_provider_requests": cumulative_requests,
            "provider_outcomes": dict(sorted(outcomes.items())),
            "provider_usage": usage,
            "confirmed_response_attempts": int(
                durable_accounting.get("confirmed_response_attempts") or 0
            ),
            "historical_failed_attempts": int(
                durable_accounting.get("historical_failed_attempts") or 0
            ),
            "historical_uncertain_attempts": int(
                durable_accounting.get("historical_uncertain_attempts") or 0
            ),
            "not_dispatched_attempts": int(
                durable_accounting.get("not_dispatched_attempts") or 0
            ),
            "released_uncertain_attempts": int(
                durable_accounting.get("released_uncertain_attempts") or 0
            ),
            "unclassified_attempts": int(
                durable_accounting.get("unclassified_attempts") or 0
            ),
            "unresolved_possible_attempts": int(
                durable_accounting.get("unresolved_possible_attempts") or 0
            ),
            "currently_unresolved_uncertain_requests": int(
                durable_accounting.get("unresolved_uncertain_requests") or 0
            ),
            "current_failed_requests": int(
                durable_accounting.get("current_failed_requests") or 0
            ),
            "current_completed_requests": int(
                durable_accounting.get("current_completed_requests") or 0
            ),
            "current_request_status": dict(
                durable_accounting.get("current_request_status") or {}
            ),
            "history_limited": bool(durable_accounting.get("history_limited")),
            "history_legacy_rows": int(
                durable_accounting.get("history_legacy_rows") or 0
            ),
            "accounting_version": durable_accounting.get("accounting_version"),
            "measured_cost_usd": durable_accounting.get("measured_cost_usd"),
            "estimated_cost_usd": durable_accounting.get("estimated_cost_usd"),
            "uncertain_cost_usd": durable_accounting.get("uncertain_cost_usd"),
            "tentative_uncertain_cost_usd": durable_accounting.get(
                "tentative_uncertain_cost_usd"
            ),
            "cost_unknown_attempts": int(
                durable_accounting.get("cost_unknown_attempts") or 0
            ),
            "unknown_potentially_billable_attempts": int(
                durable_accounting.get("unknown_potentially_billable_attempts") or 0
            ),
            # The current invocation's own activity, kept separate from the
            # cumulative run totals.
            "new_external_requests_invocation": invocation_live_requests,
            "reused_provider_results_invocation": sum(
                int((getattr(r, "provider_usage", {}) or {}).get(key) or 0)
                for r in passes
                for key in ("reused_durable", "reused_content", "reused_canonical")
            ),
            "reused_deterministic_results_invocation": sum(
                int(getattr(r, "reused_results", 0) or 0) for r in passes
            ),
            "reused_results_invocation": (
                sum(
                    int((getattr(r, "provider_usage", {}) or {}).get(key) or 0)
                    for r in passes
                    for key in (
                        "reused_durable", "reused_content", "reused_canonical"
                    )
                )
                + sum(int(getattr(r, "reused_results", 0) or 0) for r in passes)
            ),
            "durable": dict(durable_accounting),
            "invocation": {
                "passes": len(passes),
                "provider_live": invocation_live,
                "live_requests": invocation_live_requests,
                "provider_requests": invocation_provider_requests,
                "provider_outcomes": dict(sorted(outcomes.items())),
                "provider_usage": invocation_usage,
                "reused_durable": sum(
                    int((getattr(r, "provider_usage", {}) or {}).get(
                        "reused_durable"
                    ) or 0)
                    for r in passes
                ),
                "reused_content": sum(
                    int((getattr(r, "provider_usage", {}) or {}).get(
                        "reused_content"
                    ) or 0)
                    for r in passes
                ),
                "reused_canonical": sum(
                    int((getattr(r, "provider_usage", {}) or {}).get(
                        "reused_canonical"
                    ) or 0)
                    for r in passes
                ),
                "measured_cost_usd": invocation_measured,
                "estimated_cost_usd": invocation_estimated,
            },
        }

    return {
        "passes": len(passes),
        "provider_live": invocation_live,
        "live_requests": invocation_live_requests,
        "provider_requests": invocation_provider_requests,
        "provider_outcomes": dict(sorted(outcomes.items())),
        "provider_usage": invocation_usage,
        "measured_cost_usd": invocation_measured,
        "estimated_cost_usd": invocation_estimated,
    }


def _provider_outcome_counts(report: ProviderIntegrationReport | None) -> dict[str, int]:
    if report is None:
        return {}
    counts: dict[str, int] = {}
    for outcome in report.outcomes:
        counts[outcome.status] = counts.get(outcome.status, 0) + 1
    return dict(sorted(counts.items()))


# ---------------------------------------------------------------------------
# Durable lifecycle helpers (Pause / Stop / Resume / Cancel / Recover)
# ---------------------------------------------------------------------------


def _v2_tables_present(db: Database) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' "
            "AND name = 'v2_orchestration_runs'"
        ).fetchone()
        return row is not None
    except Exception:  # pragma: no cover - defensive on a legacy read-only DB
        return False


def v2_dev_status(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    """The durable lifecycle status of a run (no engine work, no provider)."""
    _require_lifecycle_db(db, env)
    if not _v2_tables_present(db):
        return {"available": False, "run_id": run_id}
    durable = V2DurableRun(db, run_id, ensure_schema=False)
    try:
        return {"available": True, **durable.status()}
    except V2DurableError:
        return {"available": False, "run_id": run_id}


def v2_dev_recover(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    """Crash recovery: re-queue deterministic work, mark uncertain provider work.

    Committed results are never touched, and an external request that may have
    been transmitted without a durable response is *not* automatically retried.
    """
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    requeued = durable.recover()
    return {
        "run_id": run_id,
        "action": "recover",
        "requeued": requeued,
        "uncertain": durable.provider_uncertain_count(),
        "status": durable.checkpoint().status,
        "counts": durable.task_counts(),
    }


def v2_dev_pause(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    durable.pause()
    return {
        "run_id": run_id,
        "action": "pause",
        "status": durable.checkpoint().status,
    }


def v2_dev_stop(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    """Cooperative, non-destructive stop (in-flight work is re-queued)."""
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    durable.stop()
    return {
        "run_id": run_id,
        "action": "stop",
        "status": durable.checkpoint().status,
    }


def v2_dev_cancel(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    """Terminal abandon: every unfinished task is cancelled and cannot be resumed."""
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    cancelled = durable.cancel()
    return {
        "run_id": run_id,
        "action": "cancel",
        "cancelled": cancelled,
        "status": durable.checkpoint().status,
    }


def v2_dev_release_uncertain(
    db: Database,
    run_id: str,
    *,
    request_fingerprint: str,
    reason: str,
    authorized_by: str = "local-operator",
    env=None,
) -> dict[str, Any]:
    """Explicitly release **one** uncertain request for a retry (operator decision).

    The request fingerprint is mandatory: a decision about one possible
    transmission can never silently release unrelated uncertain work. The state
    transition and its audit event are atomic inside the durable ledger.
    """
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    result = durable.release_uncertain(
        request_fingerprint=request_fingerprint,
        reason=reason,
        authorized_by=authorized_by,
    )
    return {
        "run_id": run_id,
        "action": "release-uncertain",
        **result,
        "status": durable.checkpoint().status,
    }


def v2_dev_resume(db: Database, run_id: str, *, env=None) -> dict[str, Any]:
    """Resume a paused/stopped run from its durable checkpoint, failing closed."""
    _require_lifecycle_db(db, env)
    durable = V2DurableRun(db, run_id)
    checkpoint = durable.checkpoint()
    if checkpoint.status == RUN_CANCELLED:
        raise V2DevError(
            f"run {run_id!r} was terminally cancelled; it cannot be resumed"
        )
    result = durable.resume(checkpoint)
    return {"run_id": run_id, "action": "resume", **result}


def _v2_last_activity(db: Database, run_id: str) -> str | None:
    """Read-only last durable V2 write time (never a reason to mutate state)."""
    try:
        row = db.conn.execute(
            "SELECT updated_at FROM v2_orchestration_runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    except Exception:  # noqa: BLE001 - absent/legacy ledger is not an activity claim
        return None
    return str(row["updated_at"]) if row is not None and row["updated_at"] else None


def v2_progress_view(db: Database, run_id: str) -> dict[str, Any] | None:
    """A read-only V2 projection in the shell's existing ``visual-status`` shape.

    Returns ``None`` when the run has no durable V2 facts (a plain V1 run). It
    never creates a table, migrates, or writes: the desktop polls this through the
    same read-only ``visual-status`` command it already uses, so V2 progress comes
    from the persisted task rows rather than an optimistic client counter.
    """
    if not _v2_tables_present(db):
        return None
    durable = V2DurableRun(db, run_id, ensure_schema=False)
    try:
        checkpoint = durable.checkpoint()
        progress = durable.progress()
        counts = durable.task_counts()
        provider_counts = durable.provider_task_counts()
    except V2DurableError:
        return None
    # Map the durable state onto the shell's existing visual vocabulary. A
    # completed execution with outstanding work is `completed_with_failures`, never
    # a clean completion.
    status = checkpoint.status
    if status == RUN_COMPLETED and progress["outstanding"] > 0:
        status = "completed_with_failures"
    if status in (RUN_PAUSING,):
        shell_status = "pausing"
    elif status == RUN_RUNNING:
        shell_status = "running"
    elif status == RUN_PLANNED:
        shell_status = "running"
    elif status == RUN_PAUSED:
        shell_status = "paused"
    elif status == RUN_STOPPED:
        shell_status = "stopped"
    elif status == RUN_CANCELLED:
        shell_status = "cancelled"
    elif status == RUN_COMPLETED:
        shell_status = "completed"
    elif status == RUN_INSUFFICIENT:
        shell_status = "insufficient"
    elif status == RUN_ERROR:
        shell_status = "failed"
    else:
        shell_status = "completed_with_failures"
    from .v2_provider_integration import OUTCOME_UNCERTAIN
    from .v2_analysis_mode import recorded_analysis_mode

    try:
        mode_record = recorded_analysis_mode(db, run_id) or {}
    except Exception:  # noqa: BLE001 - a legacy/corrupt record is not completeness
        mode_record = {}
    engineering_complete = mode_record.get("engineering_complete")
    partial_coverage = mode_record.get("partial_coverage")
    unresolved_mandatory = int(mode_record.get("unresolved_mandatory") or 0)
    unresolved_advisory = int(mode_record.get("unresolved_advisory") or 0)
    # The mode event is the outcome record, but an interrupted/failed pass may
    # leave only the initial selection event. The durable question ledger is
    # authoritative and must not be reported as "zero unresolved questions"
    # merely because the event is incomplete.
    try:
        qrow = db.conn.execute(
            "SELECT "
            "COALESCE(SUM(CASE WHEN status = 'open' AND advisory = 0 THEN 1 ELSE 0 END), 0) m, "
            "COALESCE(SUM(CASE WHEN status = 'open' AND advisory = 1 THEN 1 ELSE 0 END), 0) a "
            "FROM v2_questions WHERE run_id = ? AND plan_digest = ?",
            (run_id, durable._plan_digest()),
        ).fetchone()
        if qrow is not None:
            unresolved_mandatory = max(unresolved_mandatory, int(qrow["m"] or 0))
            unresolved_advisory = max(unresolved_advisory, int(qrow["a"] or 0))
    except Exception:  # noqa: BLE001 - absent question ledger is not a success
        pass
    if engineering_complete is None:
        engineering_complete = bool(
            checkpoint.status == RUN_COMPLETED
            and unresolved_mandatory == 0
            and int(counts.get(STATE_PENDING, 0)) == 0
            and int(counts.get(STATE_RUNNING, 0)) == 0
            and int(counts.get(STATE_FAILED, 0)) == 0
        )
    if partial_coverage is None:
        partial_coverage = not bool(engineering_complete)
    if shell_status in {"failed", "stopped", "insufficient", "cancelled"}:
        engineering_complete = False

    return {
        "run_id": run_id,
        "visual_run_id": f"v2:{run_id}",
        "analysis_mode": "v2_engineering",
        "coverage": {},
        # Wall-clock of the last durable V2 write. The shell uses this only to
        # distinguish a genuinely abandoned `running` row from a live run owned
        # by another process; absence never authorizes automatic recovery.
        "last_activity_at": _v2_last_activity(db, run_id),
        "status": shell_status,
        "durable_status": checkpoint.status,
        # Core 2: the recorded engineering completeness is part of the same
        # truthful progress contract. A completed task ledger with open mandatory
        # questions is still partial and must never read as complete.
        "engineering_complete": (
            bool(engineering_complete) if engineering_complete is not None else None
        ),
        "partial_coverage": (
            bool(partial_coverage) if partial_coverage is not None else None
        ),
        "unresolved_mandatory": unresolved_mandatory,
        "unresolved_advisory": unresolved_advisory,
        "task_states": {
            "completed": int(counts.get(STATE_COMPLETED, 0)),
            "failed": int(counts.get(STATE_FAILED, 0)),
            "skipped": int(counts.get(STATE_DEFERRED, 0)),
            "blocked": int(counts.get(STATE_BLOCKED, 0)),
            "running": int(counts.get(STATE_RUNNING, 0)),
            "pending": int(counts.get(STATE_PENDING, 0)),
            "cancelled": int(counts.get(STATE_CANCELLED, 0)),
            "uncertain": int(counts.get(STATE_UNCERTAIN, 0)),
        },
        "coverage": {},
        "interrupted_task_count": int(counts.get(STATE_UNCERTAIN, 0)),
        "progress": _shell_progress(progress, checkpoint),
        "provider_counts": provider_counts,
        "uncertain_outcome": OUTCOME_UNCERTAIN,
    }


def _shell_progress(progress: Mapping[str, Any], checkpoint: V2DurableCheckpoint) -> dict:
    """Translate the engine's durable progress into the shell's VisualProgress.

    ``terminal`` is the *genuinely completed* count. Cancelled, skipped, failed,
    blocked and uncertain work are never labelled "Lokið"; the separate task-state
    counts remain available for a truthful breakdown.
    """
    provider = progress["provider"]
    completed = int(progress["completed"])
    terminal_total = completed + int(progress["cancelled"])
    last_provider_success = progress.get("last_successful_provider_response_at")
    return {
        "overall": {
            "total": int(progress["total"]),
            "completed": completed,
            "failed": int(progress["failed"]),
            "skipped": int(progress["skipped"]),
            "running": int(progress["running"]),
            "pending": int(progress["pending"]),
            "uncertain": int(progress["uncertain"]),
            "outstanding": int(progress["outstanding"]),
            # Only genuinely completed work. ``terminal_total`` is the separately
            # named count of completed + terminally cancelled work.
            "terminal": completed,
            "terminal_total": terminal_total,
            "percent": int(progress["percent"]),
            "initial_planned": int(progress.get("initial_planned", progress["total"])),
            "followup_tasks_added": int(progress.get("followup_tasks_added", 0)),
            "workload_grew": bool(progress.get("workload_grew", False)),
        },
        "workers": {"max_concurrency": None, "active": int(progress["running"])},
        "provider": {
            "requests": int(provider["known_requests"]),
            "completed": int(provider["completed"]),
            "failed": int(provider["failed"]),
            "uncertain": int(provider["uncertain"]),
            "rate_limited": 0,
            "retried_tasks": int(provider.get("retried_tasks", 0)),
        },
        # No timing/ETA is persisted per task, so none is inferred.
        "timing": {"elapsed_s": None, "throughput_tasks_per_min": None, "eta_s": None},
        "current_stage": str(checkpoint.status),
        # Only a confirmed provider response, never arbitrary durable activity.
        "last_successful_response": (
            {"task_id": None, "at": str(last_provider_success)}
            if last_provider_success
            else None
        ),
        "resumable": bool(progress["resumable"]),
        "paused": bool(progress["paused"]),
        "pausing": bool(progress["pausing"]),
    }


__all__ = [
    "V2_DEV_RUNTIME_VERSION",
    "V2_WORKER_PILOT_VERSION",
    "WORKER_PILOT_COUNTS",
    "WORKER_PILOT_STRESS_MAX",
    "V2_DEV_RUNTIME_ENABLED",
    "ENV_V2_DEV",
    "ENV_V2_PRODUCTION",
    "ENV_V2_QUALIFICATION",
    "ENV_V2_QUALIFICATION_ROOT",
    "ENV_V2_SYNTHETIC_ROOTS",
    "V2DevError",
    "validate_worker_pilot",
    "dev_enabled",
    "production_enabled",
    "qualification_enabled",
    "runtime_enabled",
    "require_dev",
    "require_runtime",
    "authorized_synthetic_roots",
    "authorize_synthetic_data_dir",
    "authorize_production_data_dir",
    "authorize_qualification_data_dir",
    "authorize_live_data_dir",
    "authorize_synthetic_path",
    "pilot_content_fingerprint",
    "v2_pipeline_versions",
    "plan_dev_durable",
    "source_snapshot_id",
    "dev_plan_digest",
    "skill_version_fingerprint",
    "ProviderCall",
    "InstrumentedMockProvider",
    "V2DevReport",
    "run_v2_dev_analysis",
    "run_v2_dev_rounds",
    "aggregate_run_accounting",
    "v2_dev_status",
    "v2_dev_recover",
    "v2_dev_pause",
    "v2_dev_stop",
    "v2_dev_cancel",
    "v2_dev_release_uncertain",
    "v2_dev_resume",
    "v2_progress_view",
]
