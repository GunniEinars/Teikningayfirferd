#!/usr/bin/env python3
"""Read-only-ish JSON bridge between the Icelandic Tauri shell and the existing
BIM drawing analysis engine.

This adapter is deliberately thin and safe:

* It never re-implements engineering comparison rules; it calls the engine's
  public read-only contracts (``build_review_contract``,
  ``build_evidence_document``) and the safe project-file resolver
  (``resolve_source`` / ``relink_source``).
* It emits exactly one JSON object on stdout per invocation. Any diagnostic
  writing from the engine is redirected to stderr, so the caller can always
  parse stdout.
* Paths supplied by the caller are validated by the engine's resolver before any
  file is opened; the bridge never opens an arbitrary path itself.

Usage:
    python bim_bridge.py doctor
    python bim_bridge.py list-folder --path <folder>
    python bim_bridge.py runs --data-dir <dir>
    python bim_bridge.py run-status --data-dir <dir> --run-id <id>
    python bim_bridge.py run-recover --data-dir <dir> --run-id <id> [--outcome probe|completed|stopped|interrupted|failed]
    python bim_bridge.py review-contract --data-dir <dir> --run-id <id> [--visual-run-id <id>]
    python bim_bridge.py review-finding --data-dir <dir> --run-id <id> --finding-id <n> --status <s> [--note <text>]
    python bim_bridge.py review-visual-finding --data-dir <dir> --run-id <id> --visual-finding-id <n> --status <s>
    python bim_bridge.py review-findings-bulk --data-dir <dir> --run-id <id> --status <s> --request-file <json>
    python bim_bridge.py qualification-package --data-dir <dir> --run-id <id> --decisions <jsonl>
    python bim_bridge.py qualification-interpretation --data-dir <dir> --run-id <id> --task <G5-Qn>
    python bim_bridge.py qualification-draft|qualification-record|qualification-trial --data-dir <dir> --run-id <id> --task <id> --decisions <jsonl> --input-file <json> [--synthetic-test]
    python bim_bridge.py qualification-status --data-dir <dir> --run-id <id> --decisions <jsonl>
    python bim_bridge.py qualification-export --data-dir <dir> --run-id <id> --decisions <jsonl> [--out <json>]
    python bim_bridge.py review-assistant --data-dir <dir> --run-id <id> --question <text>
    python bim_bridge.py review-assistant-info
    python bim_bridge.py drawing-evidence --data-dir <dir> --run-id <id> [--visual-only|--phase3-only]
    python bim_bridge.py dimension-annotations --data-dir <dir> --run-id <id> --dev-inspection [--page-uid <uid>] [--status <status>] [--limit <n>]
    python bim_bridge.py view-references --data-dir <dir> --run-id <id> --dev-inspection
    python bim_bridge.py resolve-file --data-dir <dir> --run-id <id> --rel-path <p> [--relink-to <path>] [--project-root <dir>]
    python bim_bridge.py scan --data-dir <dir> --source <folder> [--notes <text>]
    python bim_bridge.py pipeline --data-dir <dir> --run-id <id> --step <extract|index|detect|visual>
    python bim_bridge.py visual-recover --data-dir <dir> --run-id <id> [--visual-run-id <id>]
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BRIDGE_VERSION = "1.0.0"

# Experimental OCR must never be activated by the inherited environment of an
# installed/frozen desktop sidecar. Development and isolated qualification runs
# are not frozen and keep the explicit opt-in. A future qualification package
# must enable OCR through its own build-authorized configuration, not an
# ambient environment variable.
OCR_EXPERIMENTAL_ENVS = ("BIM_OCR_EXPERIMENTAL", "BIM_OCR_FUSION")


def strip_experimental_ocr_env() -> tuple[str, ...]:
    """Remove OCR opt-in variables from a frozen production process."""

    if not getattr(sys, "frozen", False):
        return ()
    removed = []
    for name in OCR_EXPERIMENTAL_ENVS:
        if name in os.environ:
            os.environ.pop(name, None)
            removed.append(name)
    return tuple(removed)


strip_experimental_ocr_env()

# Absolute cap on higher-resolution follow-up rounds executed after the main
# visual pass. Each round only runs genuinely new (de-duplicated) region tasks,
# so in practice the loop stops after the first exhausted round; this cap exists
# so a pathological frontier can never make the run non-terminating.
DEFAULT_MAX_FOLLOWUP_ROUNDS = 2

# --- Development-only deterministic visual fixture (Phase 5B.3.1 acceptance) --
# These three environment variables are set ONLY by the isolated native
# acceptance harness. They inject deterministic, off-line scripted visual
# responses so the real GUI -> Rust job manager -> real bridge -> real SQLite
# stop/resume lifecycle can be exercised without any live provider call.
#
# They are never read by the user interface. When they are absent the production
# provider selection is byte-for-byte unchanged. When the opt-in variable is
# present but the isolated fixture is missing, unreadable or outside the
# designated isolated root, the bridge *fails closed* (raises) instead of
# falling back to a live provider.
ENV_TEST_VISUAL_FIXTURE = "BIM_TEST_VISUAL_FIXTURE"
ENV_TEST_VISUAL_RESPONSES = "BIM_TEST_VISUAL_RESPONSES"
ENV_TEST_VISUAL_ROOT = "BIM_TEST_VISUAL_ROOT"

# Keep a private handle to the real stdout for JSON; route everything else
# (including any accidental engine prints) to stderr. The real stdout is pinned
# to UTF-8 so Icelandic text survives when stdout is a pipe (Python otherwise
# uses the locale code page, e.g. cp1252).
_REAL_STDOUT = sys.stdout
try:
    _REAL_STDOUT.reconfigure(encoding="utf-8", errors="strict")  # type: ignore[attr-defined]
except Exception:  # pragma: no cover - already UTF-8 or no buffer
    pass
sys.stdout = sys.stderr


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_frozen() -> bool:
    """True when running from a packaged (PyInstaller) engine bundle.

    In a frozen onedir/onefile build the ``bim_engine`` package is embedded in
    the bundle's import archive, so it must not be located on disk relative to
    ``bim_bridge.py`` (that dev-repository layout does not exist on a target
    computer). See ``_engine_dir``.
    """
    return bool(getattr(sys, "frozen", False))


def _engine_dir() -> Path:
    if _is_frozen():
        # Packaged bundle: the ``bim_engine`` package is embedded in this
        # executable, so a source-tree location is meaningless and any ambient
        # ``BIM_ENGINE_DIR`` (a *development* override) must be ignored rather
        # than trusted. PyInstaller unpacks the bundle under ``sys._MEIPASS``
        # (onedir: the ``_internal`` directory next to the executable); that
        # path is reported by ``doctor`` purely for diagnostics.
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base).resolve()
        return Path(sys.executable).resolve().parent
    env = os.environ.get("BIM_ENGINE_DIR")
    if env:
        return Path(env).expanduser().resolve()
    # desktop/bridge/bim_bridge.py -> parents[2] is the repository root.
    return (Path(__file__).resolve().parents[2] / "bim_review_engine").resolve()


def _ensure_engine_on_path() -> Path:
    engine = _engine_dir()
    # When frozen, ``bim_engine`` is already importable from the bundle archive;
    # inserting a bogus on-disk path is unnecessary and could shadow nothing.
    if not _is_frozen() and str(engine) not in sys.path:
        sys.path.insert(0, str(engine))
    return engine


def _emit(payload: dict) -> None:
    text = json.dumps(payload, ensure_ascii=False, default=str)
    _REAL_STDOUT.write(text)
    _REAL_STDOUT.write("\n")
    _REAL_STDOUT.flush()


def _ok(data: dict, **extra) -> int:
    _emit({"ok": True, "bridge_version": BRIDGE_VERSION, "data": data, **extra})
    return 0


def _fail(message: str, code: int = 1, kind: str | None = None) -> int:
    payload: dict = {"ok": False, "bridge_version": BRIDGE_VERSION, "error": str(message)}
    if kind:
        payload["error_kind"] = kind
    _emit(payload)
    return code


def _data_dir(raw: str) -> Path:
    return Path(raw).expanduser().resolve()


def _utcnow_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def _db_path(data_dir: Path) -> Path:
    _ensure_engine_on_path()
    from bim_engine.config import DEFAULT_DB_FILENAME

    return data_dir / DEFAULT_DB_FILENAME


def _engine_config(data_dir: Path, args: argparse.Namespace | None = None):
    """Build the explicit engine configuration for a bridge command.

    The normal pipeline keeps the shipped defaults. A full offline review passes
    a typed configuration that enables the accepted deterministic V1 native
    comparison, the local OCR fusion path and the OCR-assisted V1 comparison.
    No environment variable is consulted here.
    """

    _ensure_engine_on_path()
    from bim_engine.config import Config

    full_review = bool(getattr(args, "offline_full_review", False)) if args else False
    ocr_requested = bool(getattr(args, "offline_ocr", False)) if args else False
    if full_review:
        from bim_engine.offline_review import build_full_review_config

        return build_full_review_config(
            data_dir,
            source_root=getattr(args, "source_root", None) if args else None,
            ocr_enabled=True,
            native_comparison=True,
            ocr_engineering_comparison=True,
            ocr_model_dir=getattr(args, "ocr_model_dir", None) if args else None,
            local_vlm_enabled=bool(getattr(args, "local_vlm", False)) if args else False,
            local_vlm_manifest=(
                getattr(args, "local_vlm_manifest", None) if args else None
            ),
            local_vlm_max_tasks=(
                getattr(args, "local_vlm_max_tasks", None) if args else None
            ),
        )
    cfg = Config(data_dir=data_dir)
    if ocr_requested:
        cfg.ocr_experimental_enabled = True
        cfg.ocr_fusion_enabled = True
        cfg.ocr_engineering_comparison_enabled = True
    if args is not None and getattr(args, "native_dimension_comparison", False):
        cfg.native_dimension_comparison_enabled = True
    if args is not None and getattr(args, "ocr_model_dir", None):
        requested = Path(args.ocr_model_dir).expanduser()
        cfg.ocr_model_dir_requested = requested
        cfg.ocr_model_dir = requested.resolve()
    if args is not None and getattr(args, "local_vlm", False):
        cfg.local_vlm_enabled = True
        if getattr(args, "local_vlm_manifest", None):
            cfg.local_vlm_manifest = (
                Path(args.local_vlm_manifest).expanduser().resolve()
            )
        if getattr(args, "local_vlm_max_tasks", None) is not None:
            cfg.local_vlm_max_tasks = int(args.local_vlm_max_tasks)
    return cfg


def _open(data_dir: Path, *, create: bool, args: argparse.Namespace | None = None):
    """Open the engine database.

    ``create=False`` refuses to fabricate an empty database for a directory that
    has none, so a mistyped data directory is reported honestly instead of
    silently showing zero runs.
    """
    _ensure_engine_on_path()
    from bim_engine.storage import Database

    cfg = _engine_config(data_dir, args)
    if not create:
        if not cfg.db_path.exists():
            return None, None
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    return cfg, db


class DatabaseNotReadableError(RuntimeError):
    """The database could not be opened read-only; no write was attempted.

    Raised instead of silently falling back to a write-capable open, because a
    write-capable open runs schema initialisation/migration and would mutate a
    historical database during what the caller asked to be a read.
    """


def _schema_version(db) -> int:
    """Read the recorded schema version without mutating anything (0 if absent)."""
    try:
        meta = db.conn.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()
        return int(meta["value"]) if meta and meta["value"] is not None else 0
    except (sqlite3.OperationalError, TypeError, ValueError):
        return 0


def _has_table(db, name: str) -> bool:
    try:
        return (
            db.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (name,),
            ).fetchone()
            is not None
        )
    except sqlite3.OperationalError:
        return False


def _open_ro(data_dir: Path, args: argparse.Namespace | None = None):
    """Open the engine database in a strictly read-only way.

    Read-only contract commands (``runs``, ``run-status``, ``review-contract``,
    ``drawing-evidence``, ``review-history``, ``resolve-file`` without
    ``--relink-to``, ``verify-root``) must **not** modify the database. The
    ordinary :func:`_open` path is write-capable: it creates the
    data/report/visual directories, forces the WAL journal mode and runs schema
    initialisation/migration. Running any of that during a read would silently
    migrate a historical project database.

    This path opens an SQLite URI in ``mode=ro``, marks the connection
    ``query_only`` and never calls ``ensure_dirs`` or ``init_schema``. It
    therefore opens a database of **any** schema version without migrating it:
    a legacy (pre-v8) project is read as-is, its unsupported history/revision
    features are reported honestly by the individual commands, and no schema or
    row is changed. Migration is a separate, explicit write operation
    (``upgrade-database``).

    If a read-only connection cannot be established (for example an active
    writer holds a WAL that cannot be opened read-only), this **fails closed**
    with :class:`DatabaseNotReadableError` rather than falling back to a
    write-capable open.

    ``immutable=1`` is deliberately **not** used: the database is a live,
    concurrently-updatable store, and immutable mode would let SQLite return
    stale or corrupted results.
    """
    _ensure_engine_on_path()
    from bim_engine.storage import Database

    cfg = _engine_config(data_dir, args)
    if not cfg.db_path.exists():
        return None, None
    try:
        conn = sqlite3.connect(
            cfg.db_path.as_uri() + "?mode=ro", uri=True, isolation_level=None
        )
    except sqlite3.OperationalError as exc:
        # e.g. WAL sidecar not readable read-only. A read must never fall back to
        # a write-capable open: that would migrate a historical database.
        raise DatabaseNotReadableError(
            "gagnagrunnurinn er ekki opnanlegur í lesham (annar ferill gæti haldið "
            "honum opnum með WAL). Engin breyting var gerð á gagnagrunninum; "
            "opnaðu skrifhaminn með 'upgrade-database' ef uppfæra á gagnagrunninn."
        ) from exc
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    # Reuse the engine's Database *methods* without running its write-capable
    # constructor: install the read-only connection onto a fresh instance.
    db = Database.__new__(Database)
    db.db_path = cfg.db_path
    db.conn = conn
    return cfg, db


def cmd_upgrade_database(args: argparse.Namespace) -> int:
    """Explicitly migrate a project database to the engine's schema version.

    This is the *only* read-path-adjacent place a migration is allowed to run.
    It is a deliberate, separate write operation: it opens the database
    write-capable and applies the additive v→current migration. Ordinary read
    commands never migrate, so a historical project is upgraded only when the
    caller asks for it here (or through another explicit write command).
    """
    data_dir = _data_dir(args.data_dir)
    db_path = _db_path(data_dir)
    if not db_path.exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _ensure_engine_on_path()
    from bim_engine.constants import SCHEMA_VERSION

    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        migration_backup = getattr(db, "migration_backup_path", None)
        return _ok(
            {
                "data_dir": str(data_dir),
                "db_path": str(db_path),
                "schema_version": db.get_meta("schema_version"),
                "engine_schema_version": SCHEMA_VERSION,
                "integrity": db.integrity_check(),
                "upgraded": True,
                "migration_backup": (
                    Path(migration_backup).name if migration_backup else None
                ),
            }
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_doctor(args: argparse.Namespace) -> int:
    engine = _engine_dir()
    info: dict = {
        "bridge_version": BRIDGE_VERSION,
        "python": sys.version.split()[0],
        "python_exe": sys.executable,
        "engine_dir": str(engine),
        "engine_dir_exists": engine.exists(),
        "engine_importable": False,
        "pymupdf_version": None,
        "spatial_engine_importable": False,
        "shapely_version": None,
        "geos_version": None,
        "frozen": _is_frozen(),
    }
    try:
        _ensure_engine_on_path()
        import bim_engine  # noqa: F401

        info["engine_importable"] = True
    except Exception as exc:  # pragma: no cover - environment dependent
        info["engine_import_error"] = f"{type(exc).__name__}: {exc}"
    try:
        import fitz

        info["pymupdf_version"] = getattr(fitz, "VersionBind", None) or str(
            getattr(fitz, "version", "")
        )
    except Exception as exc:  # pragma: no cover - environment dependent
        info["pymupdf_error"] = f"{type(exc).__name__}: {exc}"
    try:
        import shapely
        from bim_engine.spatial_geometry import shapely_version

        info["spatial_engine_importable"] = True
        info["shapely_version"] = shapely_version()
        info["geos_version"] = shapely.geos_version_string
    except Exception as exc:  # pragma: no cover - environment dependent
        info["spatial_error"] = f"{type(exc).__name__}: {exc}"
    return _ok(info)


def cmd_list_folder(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser()
    if not root.is_dir():
        return _fail(f"slóð er ekki mappa: {root}", 2)
    pdfs: list[Path] = []
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".pdf"):
                p = Path(dirpath) / name
                pdfs.append(p)
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    return _ok(
        {
            "folder": str(root.resolve()),
            "pdf_count": len(pdfs),
            "total_bytes": total,
            "sample": [p.name for p in pdfs[:8]],
        }
    )


def _run_counts(db, run_id: str) -> dict:
    by_status: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    phase3 = 0
    for row in db.conn.execute(
        "SELECT review_status, severity, COUNT(*) AS c FROM findings "
        "WHERE run_id = ? GROUP BY review_status, severity",
        (run_id,),
    ).fetchall():
        c = int(row["c"])
        phase3 += c
        by_status[row["review_status"] or "unset"] = by_status.get(
            row["review_status"] or "unset", 0
        ) + c
        by_severity[row["severity"] or "unset"] = by_severity.get(
            row["severity"] or "unset", 0
        ) + c
    visual = 0
    for row in db.conn.execute(
        "SELECT vf.review_status, vf.severity, COUNT(*) AS c "
        "FROM visual_findings vf JOIN visual_runs vr "
        "ON vf.visual_run_id = vr.visual_run_id WHERE vr.run_id = ? "
        "GROUP BY vf.review_status, vf.severity",
        (run_id,),
    ).fetchall():
        c = int(row["c"])
        visual += c
        by_status[row["review_status"] or "unset"] = by_status.get(
            row["review_status"] or "unset", 0
        ) + c
        by_severity[row["severity"] or "unset"] = by_severity.get(
            row["severity"] or "unset", 0
        ) + c
    return {
        "phase3": phase3,
        "visual": visual,
        "total": phase3 + visual,
        "by_review_status": by_status,
        "by_severity": by_severity,
    }


def cmd_runs(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    db_path = _db_path(data_dir)
    result: dict = {
        "data_dir": str(data_dir),
        "db_path": str(db_path),
        "db_exists": db_path.exists(),
        "runs": [],
    }
    if not db_path.exists():
        return _ok(result)
    _, db = _open_ro(data_dir)
    try:
        for run in db.list_runs():
            rid = run["run_id"]
            page_states = db.count_run_pages_by_status(rid)
            result["runs"].append(
                {
                    "run_id": rid,
                    "status": run["status"],
                    "source_root": run["source_root"],
                    "created_at": run["created_at"],
                    "started_at": run["started_at"],
                    "completed_at": run["completed_at"],
                    "total_files": run["total_files"],
                    "total_pages": run["total_pages"],
                    "notes": run["notes"],
                    "page_states": page_states,
                    "counts": _run_counts(db, rid),
                }
            )
    finally:
        db.close()
    return _ok(result)


def _review_counts(db, run_id: str) -> dict:
    return _run_counts(db, run_id)


def cmd_run_status(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.config import Config
        from bim_engine.controller import ProcessingController, RunNotFoundError

        controller = ProcessingController(db, Config(data_dir=data_dir))
        try:
            status = controller.status(args.run_id)
        except RunNotFoundError:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        status["counts"] = _review_counts(db, args.run_id)
        return _ok(status)
    finally:
        db.close()


def cmd_run_recover(args: argparse.Namespace) -> int:
    """Reconcile a stale ``running`` core run using its durable worker lease.

    This is the narrow R1 correction. The shell calls it only when it owns no
    active job for the project; the engine additionally refuses to touch a run
    whose worker lease is live. Only ``runs.status`` and one append-only
    ``run_reconciled`` event are written; no page, evidence, comparison, finding
    or human-review row is altered.
    """

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        from bim_engine.controller import RunNotFoundError
        from bim_engine.run_liveness import reconcile_run_status

        try:
            result = reconcile_run_status(
                db,
                args.run_id,
                data_dir=data_dir,
                outcome=str(getattr(args, "outcome", None) or "probe"),
                stale_after=float(getattr(args, "stale_after", None) or 90.0),
            )
        except RunNotFoundError:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        except ValueError as exc:
            return _fail(str(exc), 2, "invalid_recovery_request")
        return _ok(result)
    finally:
        db.close()


def cmd_run_source_status(args: argparse.Namespace) -> int:
    """Read-only manifest reconciliation for the fresh-review decision."""
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.config import Config
        from bim_engine.controller import ProcessingController, RunNotFoundError

        controller = ProcessingController(db, Config(data_dir=data_dir))
        try:
            state = controller.manifest_state(args.run_id)
        except RunNotFoundError:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        return _ok(state.to_dict())
    finally:
        db.close()


def cmd_review_contract(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.review_contract import build_review_contract

        contract = build_review_contract(
            db,
            args.run_id,
            getattr(args, "visual_run_id", None),
            locale=getattr(args, "locale", "is"),
        )
        return _ok(contract)
    except KeyError as exc:
        return _fail(str(exc), 4)
    finally:
        db.close()


def cmd_review_assistant(args: argparse.Namespace) -> int:
    """Read-only grounded assistant over the persisted review contract.

    The question is interpreted by the engine's explicit intent contract. No
    model, provider, network, OCR inference or write is involved. The caller
    cannot select a database or run outside the authenticated project binding.
    """

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.review_assistant import answer_question
        from bim_engine.review_contract import build_review_contract

        context = None
        raw_context = getattr(args, "context_json", None)
        if raw_context:
            try:
                context = json.loads(raw_context)
            except (TypeError, ValueError):
                return _fail("ógilt samhengisgagn (JSON)", 2)
            if not isinstance(context, dict):
                return _fail("samhengisgagn verður að vera hlutur", 2)

        locale = getattr(args, "locale", "is")
        contract = build_review_contract(db, args.run_id, locale=locale)
        answer = answer_question(
            contract,
            args.question,
            project_id=getattr(args, "project_id", None),
            context=context,
            locale=locale,
        )
        return _ok(answer)
    except KeyError as exc:
        return _fail(str(exc), 4)
    finally:
        db.close()


def cmd_review_assistant_info(args: argparse.Namespace) -> int:
    """The explicit supported-question contract (no database access)."""

    _ensure_engine_on_path()
    from bim_engine.review_assistant import assistant_info

    return _ok(assistant_info(locale=getattr(args, "locale", "is")))


def cmd_drawing_evidence(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.drawing_evidence import build_evidence_document

        doc = build_evidence_document(
            db,
            args.run_id,
            visual_run_id=getattr(args, "visual_run_id", None),
            include_phase3=not getattr(args, "visual_only", False),
            include_visual=not getattr(args, "phase3_only", False),
        )
        return _ok(doc)
    except KeyError as exc:
        return _fail(str(exc), 4)
    finally:
        db.close()


def cmd_dimension_annotations(args: argparse.Namespace) -> int:
    """DEV-only read of general dimension-annotation evidence.

    This command is deliberately gated: the installed production shell never
    passes ``--dev-inspection``. It performs no write, no migration and no
    provider call. A pre-v12 database simply reports ``available: false``.
    """
    if not getattr(args, "dev_inspection", False):
        return _fail(
            "dimension-annotation inspection is DEV-only "
            "(pass --dev-inspection from a non-production build)",
            5,
        )
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        try:
            schema_version = int(
                db.conn.execute("PRAGMA user_version").fetchone()[0]
            )
        except Exception:
            schema_version = 0
        page_rows = db.conn.execute(
            """
            SELECT rp.page_uid, rp.page_index, rf.rel_path,
                   p.width_pt, p.height_pt,
                   p.media_x0, p.media_y0, p.media_x1, p.media_y1,
                   p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1,
                   p.rect_x0, p.rect_y0, p.rect_x1, p.rect_y1,
                   p.rotation
            FROM run_pages rp
            JOIN run_files rf ON rf.run_file_id = rp.run_file_id
            JOIN pages p ON p.page_uid = rp.page_uid
            WHERE rp.run_id = ?
            """,
            (args.run_id,),
        ).fetchall()
        page_map = {
            str(row["page_uid"]): {
                "page_index": int(row["page_index"]),
                "rel_path": str(row["rel_path"]),
                "width_pt": row["width_pt"],
                "height_pt": row["height_pt"],
                "frame": {
                    "cropbox": [
                        row["crop_x0"], row["crop_y0"],
                        row["crop_x1"], row["crop_y1"],
                    ],
                    "mediabox": [
                        row["media_x0"], row["media_y0"],
                        row["media_x1"], row["media_y1"],
                    ],
                    "page_rect": [
                        row["rect_x0"], row["rect_y0"],
                        row["rect_x1"], row["rect_y1"],
                    ],
                    "rotation": row["rotation"],
                    "coordinate_origin": "top-left",
                    "coordinate_unit": "pt",
                },
            }
            for row in page_rows
        }
        rows = db.get_dimension_annotations(
            args.run_id,
            page_uid=getattr(args, "page_uid", None),
            status=getattr(args, "status", None),
        )
        view_rows = db.get_drawing_views(
            args.run_id, page_uid=getattr(args, "page_uid", None)
        )
        view_map = {str(row.get("view_key")): row for row in view_rows}
        limit = getattr(args, "limit", None)
        if limit is not None:
            rows = rows[: int(limit)]
        if not rows and schema_version < 12:
            return _ok(
                {
                    "available": False,
                    "run_id": args.run_id,
                    "schema_version": schema_version,
                    "counts": {"total": 0},
                    "annotations": [],
                    "reason": "database predates dimension-annotation evidence (schema v12)",
                }
            )
        counts: dict[str, dict[str, int]] = {}
        by_view_assignment: dict[str, int] = {}
        by_scale_authority: dict[str, int] = {}
        by_unit_status: dict[str, int] = {}
        by_annotation_kind: dict[str, int] = {}
        for row in rows:
            stage = str(row.get("stage") or "")
            status = str(row.get("status") or "")
            bucket = counts.setdefault(stage, {})
            bucket[status] = bucket.get(status, 0) + 1
            for key, target in (
                ("view_assignment", by_view_assignment),
                ("scale_authority", by_scale_authority),
                ("unit_status", by_unit_status),
                ("annotation_kind", by_annotation_kind),
            ):
                value = str(row.get(key) or "unknown")
                target[value] = target.get(value, 0) + 1
        annotations = []
        for row in rows:
            page = page_map.get(str(row.get("page_uid")), {})
            text_bbox = row.get("text_bbox") or [0.0, 0.0, 0.0, 0.0]
            region = [float(v) for v in text_bbox]
            if row.get("dimension_line") is not None and row.get("boundary0") is not None:
                line = float(row["dimension_line"])
                b0 = float(row["boundary0"])
                b1 = float(row["boundary1"])
                if row.get("orientation") == "H":
                    line_box = [b0, line, b1, line]
                else:
                    line_box = [line, b0, line, b1]
                region = [
                    min(region[0], line_box[0]),
                    min(region[1], line_box[1]),
                    max(region[2], line_box[2]),
                    max(region[3], line_box[3]),
                ]
            for key in ("association", "note_binding"):
                payload = row.get(key) or {}
                footprint = payload.get("footprint")
                if footprint and len(footprint) == 4:
                    region = [
                        min(region[0], float(footprint[0])),
                        min(region[1], float(footprint[1])),
                        max(region[2], float(footprint[2])),
                        max(region[3], float(footprint[3])),
                    ]
                note_bbox = payload.get("note_bbox")
                if note_bbox and len(note_bbox) == 4:
                    region = [
                        min(region[0], float(note_bbox[0])),
                        min(region[1], float(note_bbox[1])),
                        max(region[2], float(note_bbox[2])),
                        max(region[3], float(note_bbox[3])),
                    ]
            pad = 8.0
            annotations.append(
                {
                    **{
                        key: row.get(key)
                        for key in (
                            "annotation_key",
                            "page_uid",
                            "stage",
                            "status",
                            "printed_text",
                            "printed_value",
                            "orientation",
                            "text_bbox",
                            "dimension_line",
                            "boundary0",
                            "boundary1",
                            "span_pt",
                            "implied_mm_per_pt",
                            "declared_scale_denominator",
                            "scale_error",
                            "scale_agreement",
                            "termination",
                            "alternatives",
                            "association",
                            "note_binding",
                            "linkage",
                            "property_name",
                            "element_type",
                            "identity_scope",
                            "comparison_eligible",
                            "reason",
                            "evidence",
                            "extractor_version",
                        )
                    },
                    "view_key": row.get("view_key"),
                    "view_assignment": row.get("view_assignment") or "unknown",
                    "view_scale_status": (
                        row.get("view_scale_status") or "unresolved"
                    ),
                    "applicable_scales": row.get("applicable_scales") or [],
                    "scale_authority": (
                        row.get("scale_authority") or "unresolved"
                    ),
                    "printed_unit": row.get("printed_unit"),
                    "unit_status": row.get("unit_status") or "unresolved",
                    "annotation_kind": (
                        row.get("annotation_kind") or "unknown"
                    ),
                    "property_status": (
                        row.get("property_status") or "unknown"
                    ),
                    "view": view_map.get(str(row.get("view_key"))),
                    "page_index": page.get("page_index"),
                    "pdf_rel_path": page.get("rel_path"),
                    "page_width_pt": page.get("width_pt"),
                    "page_height_pt": page.get("height_pt"),
                    "frame": page.get("frame") or {},
                    "region": [
                        round(region[0] - pad, 3),
                        round(region[1] - pad, 3),
                        round(region[2] + pad, 3),
                        round(region[3] + pad, 3),
                    ],
                }
            )
        return _ok(
            {
                "available": True,
                "run_id": args.run_id,
                "schema_version": schema_version,
                "counts": {
                    "total": len(annotations),
                    "by_stage": counts,
                    "by_view_assignment": by_view_assignment,
                    "by_scale_authority": by_scale_authority,
                    "by_unit_status": by_unit_status,
                    "by_annotation_kind": by_annotation_kind,
                    "views_total": len(view_rows),
                },
                "views": view_rows,
                "annotations": annotations,
            }
        )
    finally:
        db.close()


def cmd_view_references(args: argparse.Namespace) -> int:
    """Read-only projection of printed view-to-view reference evidence.

    Read-only and available to the installed MAIN release: the projection never
    writes a comparison, never changes Findings and never calls a provider. The
    historical ``--dev-inspection`` flag is accepted for compatibility but is no
    longer an admission gate; the command's safety is its read-only contract.
    """
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.drawing_set_review import (
            build_review_from_context,
            load_view_reference_context,
        )

        context = load_view_reference_context(db, args.run_id)
        schema_version = context["schema_version"]
        if not context["available"]:
            return _ok(
                {
                    "available": False,
                    "run_id": args.run_id,
                    "schema_version": schema_version,
                    "counts": {"view_links_admitted": 0},
                    "groups": [],
                    "links": [],
                    "ambiguous_references": [],
                    "drawing_set_review": None,
                    "reason": context["reason"],
                }
            )
        page_map = context["page_map"]
        store = context["store"]
        projection = context["projection"]
        if projection.stale_evidence:
            return _ok(
                {
                    "available": False,
                    "run_id": args.run_id,
                    "schema_version": schema_version,
                    "evidence_versions": dict(projection.evidence_versions),
                    "stale_evidence": True,
                    "counts": {"view_links_admitted": 0},
                    "groups": [],
                    "links": [],
                    "ambiguous_references": [],
                    "refused_references": [],
                    "refused_references_total": 0,
                    "drawing_set_review": None,
                    "reason": (
                        "Tilvísanasögnun var framleidd með eldri reglum ("
                        + "; ".join(projection.stale_reasons)
                        + "); endurskoða þarf verkefnið með uppsettu greiningarvélinni."
                    ),
                }
            )
        # Phase 22: derive the package review from the same persisted evidence.
        # Read-only and deterministic; no PDF is opened and no provider is
        # called. The review is a separate issue class, not a Phase 3 finding.
        # The shared context means the UI and the exported report cannot
        # disagree about the same project's package review.
        drawing_set_review = build_review_from_context(context)
        links: list[dict] = []
        groups: dict[str, dict] = {}
        for link in projection.links:
            if not link.admitted:
                continue
            source_page = page_map.get(link.source_page_uid or "", {})
            target_page = page_map.get(link.target_page_uid or "", {})
            target_view = link.target_view_resolution.target_view
            source_view = link.source_view
            subject_keys = [s.subject_key for s in link.target_subjects]
            group_key = subject_keys[0] if len(subject_keys) == 1 else "__no_unique_subject__"
            group = groups.setdefault(
                group_key,
                {
                    "group_key": group_key,
                    "element_type": None,
                    "note_text": None,
                    "identity_scope": None,
                    "properties": [],
                    "links": [],
                    "missing_evidence": [],
                },
            )
            if len(link.target_subjects) == 1:
                subject = link.target_subjects[0]
                group["element_type"] = subject.element_type
                group["note_text"] = subject.note_text
                group["identity_scope"] = subject.identity_scope
                group["properties"] = [p.to_dict() for p in subject.properties]
                group["missing_evidence"] = list(link.missing_evidence)
            record = {
                "link_key": link.link_key,
                "reference_id": link.reference_id,
                "printed_marker_label": link.printed_marker_label,
                "raw_identifier": link.raw_identifier,
                "relationship_basis": link.relationship_basis,
                # GENERALIZATION-4G: a cross-drawing printed reference may
                # legitimately join two independent drawings whose title-block
                # revisions differ. Both revisions and the accepted distinction
                # are exposed; the link is still navigation evidence only.
                "revision_relationship": link.revision_relationship,
                "revision_difference_accepted": link.revision_difference_accepted,
                "source": {
                    "drawing_identifier": link.source_drawing_identifier,
                    "revision": link.source_revision,
                    "page_uid": link.source_page_uid,
                    "page_index": source_page.get("page_index"),
                    "rel_path": source_page.get("rel_path"),
                    "sha256": source_page.get("sha256"),
                    "size_bytes": source_page.get("size_bytes"),
                    "frame": source_page.get("frame") or {},
                    "view_key": source_view.view_key if source_view else None,
                    "heading": source_view.heading if source_view else None,
                    "scope_kind": source_view.scope_kind if source_view else None,
                    "scale_status": source_view.scale_status if source_view else None,
                    "applicable_scales": list(source_view.applicable_scales) if source_view else [],
                },
                "target": {
                    "drawing_identifier": link.target_drawing_identifier,
                    "revision": link.target_revision,
                    "page_uid": link.target_page_uid,
                    "page_index": target_page.get("page_index"),
                    "rel_path": target_page.get("rel_path"),
                    "sha256": target_page.get("sha256"),
                    "size_bytes": target_page.get("size_bytes"),
                    "frame": target_page.get("frame") or {},
                    "view_key": target_view.view_key if target_view else None,
                    "heading": target_view.heading if target_view else None,
                    "scope_kind": target_view.scope_kind if target_view else None,
                    "scale_status": target_view.scale_status if target_view else None,
                    "applicable_scales": list(target_view.applicable_scales) if target_view else [],
                    "heading_bbox": list(target_view.heading_bbox) if target_view and target_view.heading_bbox else None,
                },
                "evidence_bbox": list(link.evidence_bbox) if link.evidence_bbox else None,
                "marker_bbox": list(link.marker_bbox) if link.marker_bbox else None,
                "marker_method": link.marker_method,
                "marker_confidence": link.marker_confidence,
                "target_heading_kind": link.target_heading_kind,
                "target_heading_marker_bbox": (
                    list(link.target_heading_marker_bbox)
                    if link.target_heading_marker_bbox
                    else None
                ),
                "source_subjects": [s.to_dict() for s in link.source_subjects],
                "target_subjects": [s.to_dict() for s in link.target_subjects],
                "subject_link_status": link.subject_link_status,
                "comparison_status": link.comparison_status,
                "comparison_eligible": link.comparison_status
                == "admissible_type_level",
                "comparison_admitted": False,
                "comparison_record_written": False,
                "comparison_refusal_reason": link.comparison_refusal_reason,
                "missing_evidence": list(link.missing_evidence),
                "identity_scope": link.identity_scope,
                "reciprocal_view_link": link.reciprocal_view_link,
                "reciprocal_page_reference": link.reciprocal_page_reference,
                # GENERALIZATION-4F: source-pointer localization and the
                # stage-F correspondence scope. A region/assembly relationship
                # is never presented as a same-instance subject or comparison.
                "stage_f": (
                    {
                        "status": link.stage_f_status,
                        "qualified": link.stage_f_qualified,
                        "correspondence_scope": link.stage_f_scope,
                        "region_correspondence_admitted": (
                            link.stage_f_region_admitted
                        ),
                        "correspondence_admitted": (
                            link.stage_f_correspondence_admitted
                        ),
                        "reason": link.stage_f_reason,
                        "source_pointer": (
                            {
                                "status": link.source_pointer_status,
                                "region_bbox": (
                                    list(link.source_pointer_region_bbox)
                                    if link.source_pointer_region_bbox
                                    else None
                                ),
                                "component_count": (
                                    link.source_pointer_component_count
                                ),
                                "reason": link.source_pointer_reason,
                            }
                            if link.source_pointer_status
                            else None
                        ),
                    }
                    if link.stage_f_status
                    else None
                ),
            }
            links.append(record)
            group["links"].append(record)

        ambiguous = []
        for link in projection.links:
            if link.relationship_status != "ambiguous":
                continue
            ambiguous.append(
                {
                    "reference_id": link.reference_id,
                    "printed_marker_label": link.printed_marker_label,
                    "raw_identifier": link.raw_identifier,
                    "source_drawing_identifier": link.source_drawing_identifier,
                    "reason": link.relationship_refusal_reason
                    or link.target_view_resolution.reason,
                    "target_drawing_candidates": list(link.target_candidates),
                    "target_view_candidates": [
                        candidate.to_dict()
                        for candidate in link.target_view_resolution.candidates
                    ],
                }
            )
        refused = []
        for link in projection.links:
            if link.relationship_status != "refused":
                continue
            refused.append(
                {
                    "reference_id": link.reference_id,
                    "printed_marker_label": link.printed_marker_label,
                    "raw_identifier": link.raw_identifier,
                    "source_drawing_identifier": link.source_drawing_identifier,
                    "source_page_uid": link.source_page_uid,
                    "target_drawing_identifier": link.target_drawing_identifier,
                    "target_page_uid": link.target_page_uid,
                    "reason": link.relationship_refusal_reason
                    or link.target_view_resolution.reason,
                }
            )
        refused.sort(key=lambda item: int(item["reference_id"]))
        return _ok(
            {
                "available": True,
                "run_id": args.run_id,
                "schema_version": schema_version,
                "version": projection.to_dict().get("version"),
                "counts": dict(projection.counts),
                "by_status": dict(projection.by_status),
                "by_target_view_basis": dict(projection.by_target_view_basis),
                "by_marker_kind": dict(projection.by_marker_kind),
                "refusal_reasons": dict(projection.refusal_reasons),
                "evidence_versions": dict(projection.evidence_versions),
                "stale_evidence": False,
                "drawing_set_review": drawing_set_review,
                "groups": sorted(
                    groups.values(),
                    key=lambda g: (
                        # Subject-bearing groups contain the actionable
                        # target-side evidence and must never be hidden behind
                        # the large no-subject group in the bounded inspector.
                        0 if g.get("properties") or g.get("note_text") else 1,
                        -len(g["links"]),
                        str(g.get("element_type") or ""),
                        str(g.get("note_text") or ""),
                        str(g.get("group_key")),
                    ),
                ),
                "links": links,
                "ambiguous_references": ambiguous,
                "refused_references": refused[:40],
                "refused_references_total": len(refused),
                "limitations": [
                    "View links are printed navigation/context evidence, not proof that two views depict the same physical component.",
                    "A target engineering subject is type-level local-detail context unless an independent instance identity exists.",
                    "No Phase 20 property comparison is written; comparison_admitted can be false even when a subject is shown.",
                    "Ambiguous and refused references preserve their candidates and reasons; they are not auto-resolved.",
                ],
            }
        )
    finally:
        db.close()


def _normalize_path_key(path) -> str:
    import os as _os

    try:
        return _os.path.normcase(str(path.resolve()))
    except OSError:  # pragma: no cover - defensive
        return _os.path.normcase(str(path))


def _guard_output_not_source(db, run_id: str, out_path) -> str | None:
    """Refuse to export a report over an original registered source PDF.

    The output path is a user-selected write destination. This guard makes the
    "never modify the original PDFs" invariant hold even if the user picks a
    name that collides with a source drawing in the collection folder.
    """
    try:
        run = db.get_run(run_id)
        rows = db.conn.execute(
            "SELECT rel_path, sha256 FROM run_files WHERE run_id = ?", (run_id,)
        ).fetchall()
    except Exception:  # pragma: no cover - defensive
        return None
    if not rows:
        return None
    out_key = _normalize_path_key(out_path)
    root = run["source_root"] if run is not None else None
    if root:
        from pathlib import Path as _Path

        root_p = _Path(root)
        for r in rows:
            try:
                if _normalize_path_key(root_p / r["rel_path"]) == out_key:
                    return (
                        "Skýrslan má ekki skrifa yfir upprunalega teikningu. "
                        "Veldu aðra skrá."
                    )
            except OSError:  # pragma: no cover - defensive
                continue
    try:
        exists = out_path.exists() and out_path.is_file()
    except OSError:
        exists = False
    if exists:
        import hashlib

        digest = hashlib.sha256()
        try:
            with open(out_path, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    digest.update(chunk)
        except OSError:
            return None
        observed = digest.hexdigest()
        for r in rows:
            if r["sha256"] == observed:
                return (
                    "Skýrslan myndi skrifa yfir teikniskrá (sama innihald). "
                    "Veldu aðra skrá."
                )
    return None


def _safe_logo_path(raw: str | None, data_dir, project_root: str | None) -> str | None:
    """Accept a logo only from a controlled root (data dir or project root)."""
    if not raw:
        return None
    from pathlib import Path as _Path

    try:
        candidate = _Path(raw).expanduser().resolve()
    except OSError:
        return None
    if candidate.suffix.lower() not in (".png", ".jpg", ".jpeg") or not candidate.is_file():
        return None
    roots = [_Path(data_dir).resolve()]
    if project_root:
        try:
            roots.append(_Path(project_root).expanduser().resolve())
        except OSError:
            pass
    for root in roots:
        try:
            candidate.relative_to(root)
            return str(candidate)
        except ValueError:
            continue
    return None


def cmd_review_report(args: argparse.Namespace) -> int:
    """Generate the professional Icelandic PDF review report (read-only)."""
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    out_raw = getattr(args, "out", None)
    if not out_raw:
        return _fail("engin skráarstaðsetning var gefin fyrir skýrsluna", 2)
    from pathlib import Path as _Path

    out_path = _Path(out_raw).expanduser()
    if not out_path.is_absolute():
        return _fail("skráarstaðsetning skýrslunnar verður að vera alger slóð", 2)
    try:
        _, db = _open_ro(data_dir)
    except DatabaseNotReadableError as exc:
        return _fail(str(exc), 6)
    try:
        from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

        guard = _guard_output_not_source(db, args.run_id, out_path)
        if guard:
            return _fail(guard, 7)

        project_root = getattr(args, "project_root", None)
        options = ReportOptions(
            scope=getattr(args, "scope", None) or "confirmed",
            include_confirmed=getattr(args, "include_confirmed", None),
            include_investigation=getattr(args, "include_investigation", None),
            include_unreviewed=getattr(args, "include_unreviewed", None),
            include_rejected=getattr(args, "include_rejected", None),
            include_stale=getattr(args, "include_stale", None),
            include_history=bool(getattr(args, "include_history", False)),
            include_evidence=bool(getattr(args, "include_evidence", True)),
            include_approximate_evidence=bool(
                getattr(args, "include_approximate_evidence", True)
            ),
            project_name=getattr(args, "project_name", None),
            project_number=getattr(args, "project_number", None),
            discipline=getattr(args, "discipline", None),
            client=getattr(args, "client", None),
            stage=getattr(args, "stage", None),
            work_package=getattr(args, "work_package", None),
            report_revision=getattr(args, "report_revision", None),
            generated_by=getattr(args, "generated_by", None),
            project_root=project_root,
            visual_run_id=getattr(args, "visual_run_id", None),
            company_name=getattr(args, "company", None),
            logo_path=_safe_logo_path(getattr(args, "logo", None), data_dir, project_root),
            template=getattr(args, "template", None) or "default",
            report_kind=getattr(args, "report_kind", None) or "detailed",
            report_title=getattr(args, "report_title", None),
            locale=getattr(args, "locale", "is"),
        )
        try:
            result = build_review_report_pdf(
                db, args.run_id, options=options, output_path=str(out_path)
            )
        except KeyError as exc:
            return _fail(str(exc), 4)
        except OSError as exc:
            return _fail(f"gat ekki skrifað skýrsluna: {exc}", 5)
        except Exception as exc:  # keep the Icelandic surface, redact the detail
            from bim_engine.redaction import redact_text

            return _fail(
                f"mistókst að búa til skýrsluna: {redact_text(str(exc))}", 5
            )
        # The report result has no ``saved`` key of its own; the shell/frontend
        # contract (and the cancel path, which returns ``{"saved": false}``) expects
        # a truthful boolean. Returning the file's own success evidence explicitly
        # prevents a successful export from being reported as "no report created".
        payload = dict(result.to_dict())
        payload["saved"] = True
        return _ok(payload)
    finally:
        db.close()


_REVIEW_KIND_ALIASES = {
    "phase3": "phase3_finding",
    "phase3_finding": "phase3_finding",
    "visual": "visual_finding",
    "visual_finding": "visual_finding",
}


def _normalize_review_kind(raw: str | None) -> str | None:
    if raw is None:
        return None
    return _REVIEW_KIND_ALIASES.get(str(raw).strip().lower())


def _review_error_kind(exc: Exception) -> str:
    """Classify a review-mutation refusal so the shell can show a precise message."""
    _ensure_engine_on_path()
    from bim_engine.review_mutation import (
        ReviewConflictError,
        ReviewNotFoundError,
        ReviewValidationError,
    )

    if isinstance(exc, ReviewValidationError):
        return "review_validation"
    if isinstance(exc, ReviewNotFoundError):
        return "review_not_found"
    if isinstance(exc, ReviewConflictError):
        return "review_conflict"
    return "review_error"


def _reviewer_identity() -> str:
    """The local Windows-user identity, derived server-side.

    The bridge never accepts a reviewer identity from the caller: the caller
    (the Rust shell / GUI) must not be able to claim an arbitrary identity.
    """
    _ensure_engine_on_path()
    from bim_engine.review_mutation import local_reviewer_identity

    return local_reviewer_identity()


def _apply_review_command(args: argparse.Namespace, kind: str, finding_id: int) -> int:
    """Shared validated mutation path for both finding namespaces."""
    _ensure_engine_on_path()
    from bim_engine.review_mutation import (
        ReviewError,
        apply_review,
        list_review_events,
    )

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        try:
            outcome = apply_review(
                db,
                run_id=args.run_id,
                finding_kind=kind,
                finding_id=finding_id,
                new_status=args.status,
                note=getattr(args, "note", None),
                reviewed_by=_reviewer_identity(),
                expected_revision=getattr(args, "expected_revision", None),
            )
        except ReviewError as exc:
            # Validation/not-found/conflict are expected, truthful refusals.
            return _fail(str(exc), 5, _review_error_kind(exc))
        history = list_review_events(db, args.run_id, kind, finding_id)
        payload = outcome.to_dict()
        payload["history"] = history
        payload["event_count"] = len(history)
        return _ok(payload)
    finally:
        db.close()


def cmd_review_finding(args: argparse.Namespace) -> int:
    return _apply_review_command(args, "phase3_finding", args.finding_id)


def cmd_review_visual_finding(args: argparse.Namespace) -> int:
    return _apply_review_command(args, "visual_finding", args.visual_finding_id)


def cmd_review_findings_bulk(args: argparse.Namespace) -> int:
    """Apply one reviewer decision to explicitly identified findings.

    The request file is created by the trusted native shell and contains only
    the explicit finding identities and their expected revisions. The run id,
    status and shared explanation come from validated command arguments, and
    every item is revalidated by the engine's single review service. The whole
    batch is one transaction; a refusal changes nothing.
    """
    _ensure_engine_on_path()
    from pathlib import Path as _Path
    from bim_engine.review_mutation import (
        ReviewError,
        apply_review_batch,
    )

    raw_path = getattr(args, "request_file", None)
    if not raw_path:
        return _fail("beiðniskrá fyrir lotuyfirferð vantar", 2)
    request_path = _Path(raw_path)
    if not request_path.is_absolute():
        return _fail("beiðniskrá verður að vera alger slóð", 2)
    try:
        if request_path.stat().st_size > 2_000_000:
            return _fail("beiðniskrá er of stór", 2)
        payload = json.loads(request_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _fail(f"gat ekki lesið beiðniskrá: {exc}", 2)
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        return _fail("beiðniskrá verður að innihalda lista af atriðum", 2)

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        try:
            result = apply_review_batch(
                db,
                run_id=args.run_id,
                new_status=args.status,
                items=payload.get("items"),
                note=getattr(args, "note", None),
                reviewed_by=_reviewer_identity(),
            )
        except ReviewError as exc:
            return _fail(str(exc), 5, _review_error_kind(exc))
        return _ok(result)
    finally:
        db.close()


def cmd_review_history(args: argparse.Namespace) -> int:
    _ensure_engine_on_path()
    from bim_engine.review_mutation import (
        ReviewError,
        list_review_events,
    )

    kind = _normalize_review_kind(getattr(args, "kind", None))
    if kind is None:
        return _fail(f"óþekkt tegund athugasemdar: {args.kind}", 2)
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        # A legacy (pre-v8) database has no review_events audit table. Report that
        # honestly instead of migrating during a read; any persisted review value
        # is pre-audit history, not an event record we may invent.
        if not _has_table(db, "review_events"):
            return _ok(
                {
                    "run_id": args.run_id,
                    "finding_kind": kind,
                    "finding_id": args.finding_id,
                    "events": [],
                    "event_count": 0,
                    "audit_history_available": False,
                    "schema_version": _schema_version(db),
                    "legacy_pre_audit": True,
                    "note_is": (
                        "Söguskrá yfirferðar (review_events) er ekki til í þessum "
                        "gagnagrunni; hann er eldri en v8 og var ekki uppfærður við "
                        "lestur. Núverandi yfirferðarstaða og skýring eru varðveitt "
                        "en engin atburðaskrá er til fyrir fyrri ákvarðanir. Keyrðu "
                        "'upgrade-database' til að virkja atburðaskráningu; engar "
                        "sögulegar ákvarðanir eru búnar til."
                    ),
                }
            )
        try:
            events = list_review_events(db, args.run_id, kind, args.finding_id)
        except ReviewError as exc:
            return _fail(str(exc), 5, _review_error_kind(exc))
        return _ok(
            {
                "run_id": args.run_id,
                "finding_kind": kind,
                "finding_id": args.finding_id,
                "events": events,
                "event_count": len(events),
                "audit_history_available": True,
                # An empty history with a persisted decision means the decision
                # predates the audit table (it is pre-audit history), not that no
                # decision exists. No historical event is fabricated to fill it.
                "legacy_pre_audit": len(events) == 0,
                "schema_version": _schema_version(db),
            }
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# G5A in-app technical-drafter qualification (append-only sidecar only)
# ---------------------------------------------------------------------------


def _qualification_decisions_path(raw: str | None) -> Path:
    if not raw:
        raise ValueError("--decisions er nauðsynlegt")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ValueError("--decisions verður að vera alger slóð")
    return path


def _qualification_input(path: str | None) -> dict:
    if not path:
        raise ValueError("--input-file er nauðsynlegt")
    request_path = Path(path).expanduser()
    if not request_path.is_absolute() or not request_path.is_file():
        raise ValueError("beiðniskrá qualification fannst ekki")
    try:
        payload = json.loads(request_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"ógild qualification-beiðniskrá: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("qualification-beiðniskrá verður að vera JSON-hlutur")
    return payload


def _reviewer_identity() -> str:
    try:
        from bim_engine.review_mutation import local_reviewer_identity

        return local_reviewer_identity()
    except Exception:  # noqa: BLE001 - identity is an optional hint
        return ""


def cmd_qualification_package(args: argparse.Namespace) -> int:
    """Neutral G5 tasks and evidence anchors for one verified run (read-only)."""

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    decisions = _qualification_decisions_path(getattr(args, "decisions", None))
    try:
        from bim_engine.drafter_pilot import QualificationError
    except Exception as exc:  # noqa: BLE001 - report the real local reason
        return _fail(f"qualification módúl vantar: {exc}", 5, "qualification_refused")
    try:
        from bim_engine.drafter_pilot import (
            active_draft_record,
            evaluate_run,
            load_records,
            task_status,
            trial_status,
        )

        _, db = _open_ro(data_dir)
        try:
            evaluated = evaluate_run(db, args.run_id)
            records = load_records(decisions) if decisions.exists() else []
            status = task_status(
                records, evaluated["tasks"], evaluated["source_set_sha256"]
            )
            trials = trial_status(
                records, evaluated["trials"], evaluated["source_set_sha256"]
            )
            tasks = []
            for task in evaluated["tasks"]:
                task_status_payload = status["by_task"].get(task["task_id"])
                draft = active_draft_record(
                    records, task["task_id"], evaluated["source_set_sha256"]
                )
                if draft is not None:
                    task_status_payload = {
                        **(task_status_payload or {}),
                        "draft_form": draft.get("form"),
                    }
                tasks.append({**task, "status": task_status_payload})
            trial_payload = []
            for trial in evaluated["trials"]:
                trial_status_payload = trials["by_task"].get(trial["task_id"])
                draft = active_draft_record(
                    records, trial["task_id"], evaluated["source_set_sha256"]
                )
                if draft is not None:
                    trial_status_payload = {
                        **(trial_status_payload or {}),
                        "draft_form": draft.get("form"),
                    }
                trial_payload.append({**trial, "status": trial_status_payload})
            safe = {
                key: evaluated[key]
                for key in (
                    "available",
                    "run_id",
                    "run_status",
                    "source_set",
                    "package_sha256",
                    "source_set_sha256",
                    "engine_versions",
                    "package_engine_versions",
                    "version_mismatches",
                    "reasons",
                )
            }
            safe["tasks"] = tasks
            safe["trials"] = trial_payload
            safe["status"] = status
            safe["trial_status"] = trials
            safe["reviewer_identity_hint"] = _reviewer_identity()
            safe["attribution"] = "self_declared"
            safe["evidence_gate"] = (
                "The task package was re-verified against the persisted run. "
                "No engine conclusion is included in this payload."
            )
            return _ok(safe)
        finally:
            db.close()
    except QualificationError as exc:
        return _fail(str(exc), 5, "qualification_refused")


def cmd_qualification_interpretation(args: argparse.Namespace) -> int:
    """Explicitly reveal the engine interpretation for one verified task."""

    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        from bim_engine.drafter_pilot import QualificationError
    except Exception as exc:  # noqa: BLE001 - report the real local reason
        return _fail(f"qualification módúl vantar: {exc}", 5, "qualification_refused")
    try:
        from bim_engine.drafter_pilot import interpretation

        _, db = _open_ro(data_dir)
        try:
            return _ok(interpretation(db, args.run_id, args.task))
        finally:
            db.close()
    except QualificationError as exc:
        return _fail(str(exc), 5, "qualification_refused")


def _qualification_write(
    args: argparse.Namespace, recorder: str
) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    decisions = _qualification_decisions_path(getattr(args, "decisions", None))
    payload = _qualification_input(getattr(args, "input_file", None))
    synthetic = bool(getattr(args, "synthetic_test", False))
    record_class = "synthetic_test" if synthetic else "human_qualification"
    capture_channel = (
        "synthetic_bridge_test" if synthetic else "in_app_qualification_ui"
    )
    try:
        from bim_engine import drafter_pilot as q
    except Exception as exc:  # noqa: BLE001 - report the real local reason
        return _fail(f"qualification módúl vantar: {exc}", 5, "qualification_refused")
    try:
        cfg, db = _open_ro(data_dir)
        try:
            function = getattr(q, recorder)
            result = function(
                db,
                args.run_id,
                args.task,
                payload,
                decisions_path=decisions,
                record_class=record_class,
                capture_channel=capture_channel,
                reviewer_identity=_reviewer_identity(),
            )
            return _ok(result)
        finally:
            db.close()
    except q.QualificationError as exc:
        return _fail(str(exc), 5, "qualification_refused")


def cmd_qualification_draft(args: argparse.Namespace) -> int:
    return _qualification_write(args, "record_draft")


def cmd_qualification_record(args: argparse.Namespace) -> int:
    return _qualification_write(args, "record_decision")


def cmd_qualification_trial(args: argparse.Namespace) -> int:
    return _qualification_write(args, "record_trial")


def cmd_qualification_status(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    decisions = _qualification_decisions_path(getattr(args, "decisions", None))
    try:
        from bim_engine.drafter_pilot import QualificationError
    except Exception as exc:  # noqa: BLE001 - report the real local reason
        return _fail(f"qualification módúl vantar: {exc}", 5, "qualification_refused")
    try:
        from bim_engine.drafter_pilot import (
            evaluate_run,
            load_records,
            task_status,
            trial_status,
        )

        _, db = _open_ro(data_dir)
        try:
            evaluated = evaluate_run(db, args.run_id)
            records = load_records(decisions) if decisions.exists() else []
            return _ok(
                {
                    "run_id": args.run_id,
                    "available": evaluated["available"],
                    "source_set_sha256": evaluated["source_set_sha256"],
                    "status": task_status(
                        records,
                        evaluated["tasks"],
                        evaluated["source_set_sha256"],
                    ),
                    "trial_status": trial_status(
                        records,
                        evaluated["trials"],
                        evaluated["source_set_sha256"],
                    ),
                }
            )
        finally:
            db.close()
    except QualificationError as exc:
        return _fail(str(exc), 5, "qualification_refused")


def cmd_qualification_export(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    decisions = _qualification_decisions_path(getattr(args, "decisions", None))
    out_raw = getattr(args, "out", None)
    try:
        from bim_engine.drafter_pilot import QualificationError
    except Exception as exc:  # noqa: BLE001 - report the real local reason
        return _fail(f"qualification módúl vantar: {exc}", 5, "qualification_refused")
    try:
        from bim_engine.drafter_pilot import export_summary

        _, db = _open_ro(data_dir)
        try:
            summary = export_summary(
                db, args.run_id, decisions_path=decisions
            )
        finally:
            db.close()
        result: dict = {"summary": summary}
        if out_raw:
            out_path = Path(out_raw).expanduser()
            if not out_path.is_absolute():
                return _fail("--out verður að vera alger slóð", 2)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(summary, indent=2, ensure_ascii=False, default=str) + "\n",
                encoding="utf-8",
            )
            result["out_path"] = str(out_path)
        return _ok(result)
    except QualificationError as exc:
        return _fail(str(exc), 5, "qualification_refused")


def cmd_resolve_file(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    # A relink records an audit event, so it needs a write-capable connection;
    # a plain resolve is a read-only operation.
    if getattr(args, "relink_to", None):
        _, db = _open(data_dir, create=False)
    else:
        _, db = _open_ro(data_dir)
    try:
        from bim_engine.project_files import (
            ProjectFileError,
            relink_source,
            resolve_source,
        )

        try:
            if getattr(args, "relink_to", None):
                result = relink_source(
                    db,
                    args.run_id,
                    args.rel_path,
                    args.relink_to,
                    project_root=getattr(args, "project_root", None),
                )
            else:
                result = resolve_source(
                    db,
                    args.run_id,
                    args.rel_path,
                    project_root=getattr(args, "project_root", None),
                )
        except ProjectFileError as exc:
            return _fail(f"{type(exc).__name__}: {exc}", 5)
        return _ok(result.to_dict())
    finally:
        db.close()


def cmd_ocr_status(args: argparse.Namespace) -> int:
    """Report local OCR readiness without inference, migration or network access."""

    data_dir = _data_dir(args.data_dir) if getattr(args, "data_dir", None) else Path.cwd()
    try:
        cfg = _engine_config(data_dir, args)
        from bim_engine.offline_review import ocr_status

        return _ok(ocr_status(cfg))
    except Exception as exc:  # noqa: BLE001 - report the real local limitation
        return _fail(f"{type(exc).__name__}: {exc}", 5)


def cmd_services_status(args: argparse.Namespace) -> int:
    """Report readiness of every local analysis service (probes only, no inference)."""

    data_dir = _data_dir(args.data_dir) if getattr(args, "data_dir", None) else Path.cwd()
    try:
        cfg = _engine_config(data_dir, args)
        from bim_engine.services_status import build_services_status

        return _ok(build_services_status(cfg))
    except Exception as exc:  # noqa: BLE001 - report the real local limitation
        return _fail(f"{type(exc).__name__}: {exc}", 5)


def cmd_local_vlm_status(args: argparse.Namespace) -> int:
    """Report local visual-assistance readiness without inference or network use."""

    data_dir = _data_dir(args.data_dir) if getattr(args, "data_dir", None) else Path.cwd()
    try:
        cfg = _engine_config(data_dir, args)
        from bim_engine.offline_review import local_vlm_status

        return _ok(
            local_vlm_status(
                cfg, verify_hashes=bool(getattr(args, "verify_hashes", False))
            )
        )
    except Exception as exc:  # noqa: BLE001 - report the real local limitation
        return _fail(f"{type(exc).__name__}: {exc}", 5)


def cmd_vlm_assist(args: argparse.Namespace) -> int:
    """Run the bounded advisory local-VLM pass for an existing run (explicit)."""

    data_dir = _data_dir(args.data_dir)
    cfg, db = _open(data_dir, create=False, args=args)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        from bim_engine.visual_controller import AnalysisControl
        from bim_engine.vlm_assist import latest_report, run_vlm_assist

        if db.get_run(args.run_id) is None:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        control = AnalysisControl.for_run(data_dir, args.run_id)
        report = run_vlm_assist(
            db,
            cfg,
            args.run_id,
            cancel=lambda: control.requested_action() == "stop",
            pause_check=lambda: control.requested_action() in ("pause", "stop"),
            max_tasks=getattr(args, "max_tasks", None),
            use_cache=not bool(getattr(args, "no_cache", False)),
        )
        payload = report.to_dict()
        payload["latest"] = latest_report(data_dir, args.run_id)
        return _ok(payload)
    finally:
        db.close()


def cmd_scan(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    cfg, db = _open(data_dir, create=True, args=args)
    try:
        from bim_engine.controller import ProcessingController

        # A real Config is used so the recorded engine version is accurate.
        controller = ProcessingController(db, cfg)
        run_id = controller.create_run(args.source, notes=args.notes)
        status = controller.status(run_id)
        return _ok(status)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"{type(exc).__name__}: {exc}", 6)
    finally:
        db.close()


def cmd_verify_root(args: argparse.Namespace) -> int:
    """Verify that every registered file resolves under a candidate root.

    Used for user-directed relinking when a collection folder has moved: the
    candidate root is accepted only if the files' bytes still match the stored
    identities.
    """
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    _, db = _open_ro(data_dir)
    try:
        from bim_engine.project_files import resolve_source

        tally: dict[str, int] = {}
        total = 0
        for run_file in db.get_run_files(args.run_id):
            total += 1
            res = resolve_source(
                db, args.run_id, run_file["rel_path"], project_root=args.project_root
            )
            tally[res.status] = tally.get(res.status, 0) + 1
        return _ok(
            {
                "total": total,
                "tally": tally,
                "project_root": str(Path(args.project_root).resolve()),
                "ok_all": tally.get("resolved", 0) + tally.get("relinked", 0) == total,
            }
        )
    finally:
        db.close()


def cmd_inspect_folder(args: argparse.Namespace) -> int:
    """List a drawing folder without touching the originals.

    Reports every PDF (relative path + size), any file that cannot be stat'ed
    (inaccessible) and any non-PDF file (unsupported). No hashing or indexing
    happens here, so this is cheap even for a large collection.
    """
    root = Path(args.path).expanduser()
    if not root.is_dir():
        return _fail(f"slóð er ekki mappa: {root}", 2)
    pdfs: list[dict] = []
    unsupported: list[str] = []
    inaccessible: list[str] = []
    total = 0
    subfolders: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir != ".":
            subfolders.append(rel_dir.replace("\\", "/"))
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = os.path.relpath(p, root).replace("\\", "/")
            if not name.lower().endswith(".pdf"):
                unsupported.append(rel)
                continue
            try:
                size = p.stat().st_size
            except OSError as exc:
                inaccessible.append(f"{rel} ({type(exc).__name__})")
                continue
            pdfs.append({"rel_path": rel, "name": name, "size_bytes": size})
            total += size
    return _ok(
        {
            "folder": str(root.resolve()),
            "pdf_count": len(pdfs),
            "total_bytes": total,
            "files": pdfs,
            "unsupported": unsupported[:200],
            "unsupported_count": len(unsupported),
            "inaccessible": inaccessible[:200],
            "inaccessible_count": len(inaccessible),
            "subfolders": subfolders[:200],
        }
    )


def cmd_project_metadata(args: argparse.Namespace) -> int:
    """Build a source-grounded project-metadata draft (local, no model calls).

    ``--ocr`` selectively enables the existing pinned local OCR engine for
    title-block fields the native text layer did not establish. It never calls a
    provider and the build gate still fails closed for an unqualified frozen
    build.
    """
    _ensure_engine_on_path()
    source = Path(args.source).expanduser()
    if not source.is_dir():
        return _fail(f"slóð er ekki mappa: {source}", 2)
    try:
        from bim_engine.project_metadata import (
            ProjectMetadataError,
            build_project_draft,
        )

        draft = build_project_draft(
            source,
            limit=max(1, int(getattr(args, "limit", 8) or 8)),
            profile_name=getattr(args, "profile", None) or "auto",
            ocr=bool(getattr(args, "ocr", False)),
            ocr_model_dir=(
                Path(args.ocr_model_dir).expanduser()
                if getattr(args, "ocr_model_dir", None)
                else None
            ),
            locale=getattr(args, "locale", "is"),
        )
    except ProjectMetadataError as exc:
        return _fail(str(exc), 4)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"{type(exc).__name__}: {exc}", 5)
    payload = draft.to_dict()
    if getattr(args, "out", None):
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return _ok(payload)


def cmd_project_metadata_ai(args: argparse.Namespace) -> int:
    """Local draft plus *optional*, authorized DeepSeek visual refinement.

    The local deterministic draft is always built first and is authoritative
    where it produced evidence. A live provider is only used when the caller has
    passed ``--authorize`` **and** ``--authorize-collection`` (rendered crops are
    drawing data). Without authorization the local draft is returned unchanged
    and no source data leaves the machine.
    """
    _ensure_engine_on_path()
    from bim_engine.project_metadata import ProjectMetadataError, build_project_draft

    source = Path(args.source).expanduser()
    if not source.is_dir():
        return _fail(f"slóð er ekki mappa: {source}", 2)
    limit = max(1, int(getattr(args, "limit", 8) or 8))
    try:
        draft = build_project_draft(
            source,
            limit=limit,
            profile_name=getattr(args, "profile", None) or "auto",
            ocr=bool(getattr(args, "ocr", False)),
            ocr_model_dir=(
                Path(args.ocr_model_dir).expanduser()
                if getattr(args, "ocr_model_dir", None)
                else None
            ),
            locale=getattr(args, "locale", "is"),
        )
    except ProjectMetadataError as exc:
        return _fail(str(exc), 4)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"{type(exc).__name__}: {exc}", 5)

    provider_name = (getattr(args, "provider", None) or "deepseek").strip()
    model = getattr(args, "model", None)
    authorized = bool(getattr(args, "authorize", False))
    collection_authorized = bool(getattr(args, "authorize_collection", False))

    payload = draft.to_dict()
    payload["ai_provider"] = provider_name
    payload["ai_authorized"] = authorized and (
        collection_authorized or provider_name in ("null", "scripted")
    )

    def _local_only(note: str) -> int:
        draft.ai_used = False
        draft.ai_note = note
        out = draft.to_dict()
        out["ai_provider"] = provider_name
        out["ai_authorized"] = False
        out["refinement"] = {
            "provider_calls": 0,
            "fields_considered": [],
            "fields_filled": [],
            "fields_suggested": [],
            "truncated": False,
            "note_is": note,
        }
        return _ok(out)

    if provider_name in ("null", "scripted"):
        return _local_only(
            "Engin lifandi AI-þjónusta er stillt; staðbundin drög eru notuð."
        )
    if not authorized or not collection_authorized:
        return _local_only(
            "Heimild fyrir utanaðkomandi myndgreiningu vantar; staðbundin drög "
            "eru notuð án þess að senda gögn."
        )

    from bim_engine.project_metadata_ai import fields_needing_refinement, refine_project_draft
    from bim_engine.vision import VisionConfig, build_provider

    vcfg = VisionConfig(
        provider=provider_name,
        model=model,
        timeout_s=float(getattr(args, "timeout_s", None) or 90.0),
        authorized=True,
        collection_authorized=True,
        thinking=getattr(args, "thinking", None),
        reasoning_effort=getattr(args, "reasoning_effort", None),
        json_mode=True,
        max_retries=int(getattr(args, "provider_retries", None) or 1),
    )
    if not vcfg.api_key_present():
        return _local_only(
            "Enginn API-lykill er tiltækur; staðbundin drög eru notuð."
        )
    considered = fields_needing_refinement(draft)
    try:
        provider = build_provider(vcfg)
    except Exception as exc:  # noqa: BLE001
        return _local_only(f"Ekki tókst að byggja AI-þjónustu ({type(exc).__name__}).")
    refined = refine_project_draft(
        draft,
        source,
        provider,
        max_crops=max(1, int(getattr(args, "max_crops", None) or 2)),
        dpi=float(getattr(args, "dpi", None) or 200.0),
        timeout_s=float(getattr(args, "timeout_s", None) or 90.0),
        model=model,
        thinking=getattr(args, "thinking", None),
        reasoning_effort=getattr(args, "reasoning_effort", None),
    )
    out = refined.to_dict()
    out["ai_provider"] = provider_name
    out["ai_authorized"] = True
    out["refinement"] = {
        "provider_calls": 1 if refined.ai_used else 0,
        "fields_considered": considered,
        "fields_filled": [f.key for f in refined.fields if f.visually_inferred],
        "fields_suggested": [
            f.key for f in refined.fields if f.visual_value and not f.visually_inferred
        ],
        "truncated": False,
        "note_is": refined.ai_note,
    }
    if getattr(args, "out", None):
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return _ok(out)


# ---------------------------------------------------------------------------
# In-process analysis pipeline
#
# Each step is executed *inside this Python process* (not a grandchild), so that
# killing the bridge on "stop" reliably terminates the analysis and leaves the
# run resumable. The engine controllers are used unchanged; no engineering
# logic is re-implemented here.
# ---------------------------------------------------------------------------

PIPELINE_STEPS = ("extract", "index", "reconcile", "detect", "visual")


def _apply_dev_visual_fixture(vcfg, data_dir: Path) -> None:
    """Inject a deterministic off-line visual provider for the isolated native
    acceptance harness (see the module note above).

    Activated only by ``BIM_TEST_VISUAL_FIXTURE=1``. It is never reachable from
    the user interface, and it refuses (fails closed) unless *both* the engine
    data dir and the responses file resolve inside the explicitly designated
    ``BIM_TEST_VISUAL_ROOT`` (a symlink that escapes the root is rejected). No
    production provider behaviour is changed when the opt-in variable is absent.
    """
    if os.environ.get(ENV_TEST_VISUAL_FIXTURE) != "1":
        return
    _ensure_engine_on_path()
    from bim_engine.constants import PROVIDER_SCRIPTED
    from bim_engine.vision import VisionConfigError

    responses_raw = os.environ.get(ENV_TEST_VISUAL_RESPONSES)
    root_raw = os.environ.get(ENV_TEST_VISUAL_ROOT)
    if not responses_raw or not root_raw:
        raise VisionConfigError(
            f"{ENV_TEST_VISUAL_FIXTURE} requires {ENV_TEST_VISUAL_RESPONSES} "
            f"and {ENV_TEST_VISUAL_ROOT}"
        )
    # Resolve through symlinks before the containment check, so a link that
    # points outside the isolated root is rejected rather than trusted.
    root = Path(root_raw).expanduser().resolve()
    data = Path(data_dir).expanduser().resolve()
    responses_path = Path(responses_raw).expanduser().resolve()

    def _inside(candidate: Path) -> bool:
        try:
            return os.path.commonpath([str(root), str(candidate)]) == str(root)
        except ValueError:  # different drives -> not inside
            return False

    if not _inside(data):
        raise VisionConfigError(
            "refusing the test visual fixture: the engine data dir is not inside "
            f"the isolated {ENV_TEST_VISUAL_ROOT}"
        )
    if not _inside(responses_path):
        raise VisionConfigError(
            "refusing the test visual fixture: the responses file is not inside "
            f"the isolated {ENV_TEST_VISUAL_ROOT}"
        )
    if not responses_path.is_file():
        raise VisionConfigError(
            f"test visual fixture responses file not found: {responses_path}"
        )
    try:
        responses = json.loads(responses_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise VisionConfigError(
            f"invalid test visual fixture responses: {exc}"
        ) from exc
    if not isinstance(responses, dict) or not responses:
        raise VisionConfigError(
            "test visual fixture responses must be a non-empty JSON object"
        )
    vcfg.provider = PROVIDER_SCRIPTED
    vcfg.model = "scripted-fixture-v1"
    vcfg.authorized = True
    vcfg.params["responses"] = responses


def _vision_config_from_args(args: argparse.Namespace):
    _ensure_engine_on_path()
    from bim_engine.vision import VisionConfig

    provider = getattr(args, "provider", None) or "null"
    vcfg = VisionConfig(
        provider=provider,
        model=getattr(args, "model", None),
        base_url=getattr(args, "base_url", None),
        timeout_s=float(getattr(args, "timeout_s", None) or 120.0),
        max_output_tokens=getattr(args, "max_output_tokens", None),
        dpi=float(getattr(args, "dpi", None) or 144.0),
        max_pixels=int(getattr(args, "max_pixels", None) or 8_000_000),
        authorized=bool(getattr(args, "authorize", False)),
        collection_authorized=bool(getattr(args, "authorize_collection", False)),
        reasoning_effort=getattr(args, "reasoning_effort", None),
        image_detail=getattr(args, "image_detail", None),
        # Unset means "use the provider's documented default" (DeepSeek: 2; the
        # Phase 5J correction keeps an explicit 0 as exactly zero). The previous
        # ``or 0`` silently disabled the small, finite retry budget the app's
        # design assumes for recoverable transport/provider failures.
        max_retries=(
            None
            if getattr(args, "provider_retries", None) is None
            else int(args.provider_retries)
        ),
        adaptive_tiling=not getattr(args, "no_adaptive_tiling", False),
    )
    _apply_dev_visual_fixture(vcfg, _data_dir(getattr(args, "data_dir", "")))
    return vcfg


def _budget_from_args(args: argparse.Namespace):
    _ensure_engine_on_path()
    from bim_engine.visual_planning import VisualBudget

    concurrency = getattr(args, "max_concurrency", None)
    return VisualBudget(
        max_tasks=getattr(args, "max_tasks", None),
        max_pages=getattr(args, "max_pages", None),
        max_images=getattr(args, "max_images", None),
        max_input_tokens=getattr(args, "max_input_tokens", None),
        max_output_tokens=getattr(args, "max_budget_output_tokens", None),
        max_cost=getattr(args, "max_cost", None),
        # Clamp to the engine's hard ceiling (defence in depth; the engine also
        # clamps). 1 = the deterministic serial baseline.
        max_concurrency=max(1, min(int(concurrency), 32)) if concurrency else 1,
    )


def _run_extract(cfg, db, run_id: str, args) -> dict:
    from bim_engine.controller import ProcessingController

    controller = ProcessingController(db, cfg)
    outcome = controller.resume(run_id, limit=getattr(args, "limit", None))
    return {"step": "extract", "run_id": run_id, "status": getattr(outcome, "status", None)}


def _run_index(cfg, db, run_id: str, args) -> dict:
    from bim_engine.indexing import IndexingController

    controller = IndexingController(db, cfg)
    outcome = controller.index_run(
        run_id, limit=getattr(args, "limit", None), do_reconcile=True
    )
    return {
        "step": "index",
        "run_id": run_id,
        "status": getattr(outcome, "status", None),
        "indexed": getattr(outcome, "indexed", None),
        "references": getattr(outcome, "references", None),
        # Read coverage is separate from task completion. This is diagnostic
        # data; existing UI labels are not changed in Stage 3.
        "analysis_coverage": getattr(outcome, "analysis_coverage", None),
        "coverage_status": getattr(outcome, "coverage_status", None),
    }


def _run_reconcile(cfg, db, run_id: str, args) -> dict:
    from bim_engine.indexing import IndexingController

    controller = IndexingController(db, cfg)
    result = controller.reconcile(run_id)
    return {"step": "reconcile", "run_id": run_id, "result": result}


def _run_detect(cfg, db, run_id: str, args) -> dict:
    from bim_engine.constants import DET_COMPLETED, DET_FAILED, DET_RUNNING, RULE_SET_VERSION
    from bim_engine.detection import DetectionController
    from bim_engine.index_store import IndexStore

    controller = DetectionController(db, cfg)
    store = getattr(controller, "store", None)
    latest = (
        store.latest_detection(run_id)
        if store is not None and hasattr(store, "latest_detection")
        else None
    )
    meta = IndexStore(db).get_index_meta(run_id) if latest is not None else None
    current_digest = str(meta["digest"] or "") if meta is not None else ""
    reusable = bool(
        latest is not None
        and str(latest["status"]) in (DET_COMPLETED, DET_FAILED)
        and str(latest["rule_set_version"]) == RULE_SET_VERSION
        and str(latest["index_digest"] or "") == current_digest
    )
    if getattr(args, "resume", False) and latest is not None and str(
        latest["status"]
    ) == DET_RUNNING:
        outcome = controller.detect(run_id, resume=True)
        reused = False
    elif getattr(args, "resume", False) and reusable:
        # Resume must not re-evaluate every V1 rule when the indexed evidence and
        # rule-set version are unchanged. The native comparison is idempotent and
        # is refreshed below; findings/upserts keep their identity.
        comparison = _refresh_native_comparison(cfg, db, run_id)
        status = controller.status(run_id, str(latest["detection_id"]))
        states = status.get("rule_states") or {}
        return {
            "step": "detect",
            "run_id": run_id,
            "detection_id": str(latest["detection_id"]),
            "status": status.get("status"),
            "reused": True,
            "rules_failed": sum(
                1 for value in states.values() if value == "failed"
            ),
            "analysis_coverage": None,
            "coverage_status": None,
            "native_dimension_comparison": comparison,
            "adaptive_analysis": None,
        }
    else:
        outcome = controller.detect(run_id)
        reused = False
    return {
        "step": "detect",
        "run_id": run_id,
        "detection_id": getattr(outcome, "detection_id", None),
        "status": getattr(outcome, "status", None),
        "reused": reused,
        "rules_failed": getattr(outcome, "rules_failed", None),
        "analysis_coverage": getattr(outcome, "analysis_coverage", None),
        "coverage_status": getattr(outcome, "coverage_status", None),
        # Stage 4B-2R: the only authoritative source of the comparison status is
        # the detection result. ``None`` when the flag is OFF.
        "native_dimension_comparison": getattr(
            outcome, "native_dimension_comparison", None
        ),
        "adaptive_analysis": getattr(outcome, "adaptive_analysis", None),
    }


def _pipeline_with_local_vlm(cfg, db, args, step: str, result: dict) -> dict:
    """Attach the bounded, advisory local-VLM pass to a full-review detect step.

    The deterministic result is authoritative. A local model problem (missing
    assets, timeout, unparseable answer) is recorded as a truthful limitation and
    never turns the deterministic analysis into a failure. No cloud provider is
    consulted and no comparison/finding is created by this pass.
    """
    if step != "detect" or not bool(getattr(cfg, "local_vlm_enabled", False)):
        return result
    try:
        from bim_engine.visual_controller import AnalysisControl
        from bim_engine.vlm_assist import run_vlm_assist

        control = AnalysisControl.for_run(Path(cfg.data_dir), args.run_id)

        def _pause() -> bool:
            return control.requested_action() in ("pause", "stop")

        def _cancel() -> bool:
            return control.requested_action() == "stop"

        report = run_vlm_assist(
            db,
            cfg,
            args.run_id,
            cancel=_cancel,
            pause_check=_pause,
            max_tasks=getattr(args, "local_vlm_max_tasks", None),
        )
        payload = report.to_dict()
        payload["machine_stale"] = False
        wrapped = dict(result)
        wrapped["local_vlm"] = payload
        return wrapped
    except Exception as exc:  # noqa: BLE001 - advisory pass must not abort engineering
        from bim_engine.vlm_assist import VLM_ASSIST_VERSION

        wrapped = dict(result)
        wrapped["local_vlm"] = {
            "run_id": getattr(args, "run_id", None),
            "version": VLM_ASSIST_VERSION,
            "status": "failed",
            "coverage": {
                "executed": 0,
                "engineering_admitted": 0,
                "comparisons_created": 0,
                "findings_created": 0,
            },
            "limitations": [
                {
                    "code": "local_vlm_pass_exception",
                    "detail": f"{exc.__class__.__name__}: {exc}",
                }
            ],
        }
        try:
            db.add_error(
                args.run_id,
                "local_vlm",
                f"local_vlm_{exc.__class__.__name__}",
                str(exc) or exc.__class__.__name__,
            )
        except Exception:  # noqa: BLE001 - diagnostics only
            pass
        return wrapped


def _refresh_native_comparison(cfg, db, run_id: str) -> dict | None:
    """Run the idempotent accepted V1 comparison when enabled (no provider)."""

    if not (
        getattr(cfg, "native_dimension_comparison_enabled", False)
        or getattr(cfg, "ocr_engineering_comparison_enabled", False)
    ):
        return None
    try:
        from bim_engine.index_store import IndexStore
        from bim_engine.native_dimension_comparison import (
            run_native_dimension_comparison,
        )

        report = run_native_dimension_comparison(
            db, run_id, config=cfg, index_store=IndexStore(db)
        )
        return report.to_dict() if hasattr(report, "to_dict") else None
    except Exception as exc:  # fail closed: a failed refresh is never complete
        db.add_error(
            run_id,
            "native_dimension_comparison",
            f"comparison_{exc.__class__.__name__}",
            str(exc) or exc.__class__.__name__,
        )
        return {
            "status": "failed",
            "error": f"{exc.__class__.__name__}: {exc}",
            "pairs_refused": 0,
        }


def _run_visual(cfg, db, run_id: str, args) -> dict:
    from bim_engine.visual_controller import AnalysisControl, VisualController
    from bim_engine.vision import build_provider
    from bim_engine.v2_analysis_mode import (
        ANALYSIS_MODE_V2_ENGINEERING,
        normalize_analysis_mode,
    )

    # The analysis mode is explicit and opt-in. An absent/`v1` value keeps the
    # shipped V1 pipeline below completely unchanged; only an explicit
    # `v2_engineering` selection runs the integrated V2 engineering layer.
    analysis_mode = normalize_analysis_mode(getattr(args, "analysis_mode", None))
    if analysis_mode == ANALYSIS_MODE_V2_ENGINEERING:
        return _run_v2_analysis(cfg, db, run_id, args)

    # A run may never silently change mode: a V1 selection on a run already bound
    # to the V2 engineering mode fails closed (no silent downgrade). A run with no
    # recorded mode is V1 and this is a no-op.
    from bim_engine.v2_analysis_mode import select_analysis_mode

    select_analysis_mode(
        db, run_id, analysis_mode, is_resume=bool(getattr(args, "resume", False))
    )

    vcfg = _vision_config_from_args(args)
    provider = build_provider(vcfg)
    controller = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    allow_unbounded = bool(getattr(args, "allow_unbounded", False))
    dry_run = bool(getattr(args, "dry_run", False))
    skills_enabled = bool(getattr(args, "skills", False))
    budget = _budget_from_args(args)
    # The durable cooperative-control channel (Pause) lives next to the engine
    # data, keyed by run id, and is written by the shell (see `visual-control`).
    control = AnalysisControl.for_run(_data_dir(args.data_dir), run_id)
    outcome = controller.run(
        run_id,
        visual_run_id=getattr(args, "visual_run_id", None),
        phase=getattr(args, "phase", None) or "full",
        budget=budget,
        limit=getattr(args, "limit", None),
        resume=bool(getattr(args, "resume", False)),
        dry_run=dry_run,
        # An authorized full analysis runs to its natural end without an
        # artificial spend ceiling. The caller records this explicit decision
        # only after the project's cloud consent has been verified; the engine
        # still keeps its technical loop guards (duplicate-call detection,
        # bounded retries, finite task plan).
        allow_unbounded=allow_unbounded,
        control=control,
        # Phase 8: the Engineering Skills stage is opt-in per run. It is recorded
        # on the visual run at plan time; a resumed historical run that was
        # created without it (skills_enabled=0) is never retroactively processed.
        skills_enabled=skills_enabled,
    )
    # Targeted follow-up: after the main pass, queue genuinely new, higher-detail
    # evidence for the unresolved/failed/flagged regions and execute it. This is a
    # *finite* strategy: the planner only emits tasks that render a different
    # image (anchored crops, or new page tiles), identical work is de-duplicated
    # by the persisted task key, and an absolute round cap bounds the loop. An
    # unchanged whole-page image is never re-sent with the same question.
    followup = {"enabled": False, "rounds": 0, "enqueued": 0, "planned": 0, "skipped": 0}
    outcome_status = getattr(outcome, "status", None)
    if (
        allow_unbounded
        and not dry_run
        and outcome_status not in ("blocked", "failed", "paused")
    ):
        followup = _run_visual_followups(controller, db, run_id, outcome, args)
        outcome = followup["outcome"]
        outcome_status = getattr(outcome, "status", None)
    data = outcome.to_dict() if hasattr(outcome, "to_dict") else {}
    data["step"] = "visual"
    data["run_id"] = run_id
    # A cooperative Pause is a clean, resumable stop: the shell must not treat it
    # as either a completed pass or a failure.
    data["paused"] = outcome_status == "paused"
    # Diagnostic contract for this step (the app's authoritative state remains the
    # persisted tasks/coverage read by `visual-status`; this only summarises what
    # the follow-up pass did and is asserted by the bridge tests).
    data["followup"] = {
        "enabled": followup["enabled"],
        "rounds": followup["rounds"],
        "enqueued": followup["enqueued"],
        "planned": followup["planned"],
        "skipped": followup["skipped"],
        # Operator-control contract: when a round would exceed the approved
        # follow-up task budget it is NOT enqueued; the proposed workload and its
        # cost estimate are returned so the shell can present an approval prompt.
        "approval_required": followup.get("approval_required", False),
        "estimate": followup.get("last_estimate"),
    }
    return data


def _run_visual_followups(controller, db, run_id: str, outcome, args) -> dict:
    """Execute bounded higher-resolution follow-up rounds for unresolved regions.

    Returns the final outcome plus a small accounting summary. Read-only with
    respect to the deterministic findings: it only enqueues/runs the engine's own
    follow-up tasks, reusing the existing planner. `planned` counts every
    candidate the planner produced; `skipped` counts those it rejected because
    they would re-send an unchanged image (no useful new evidence).
    """
    from bim_engine.constants import VTASK_PENDING
    from bim_engine.visual_controller import AnalysisControl
    from bim_engine.visual_planning import VisualPlanner

    raw_data_dir = getattr(args, "data_dir", None)
    control = (
        AnalysisControl.for_run(_data_dir(raw_data_dir), run_id)
        if raw_data_dir else None
    )
    summary = {
        "enabled": True, "rounds": 0, "enqueued": 0, "planned": 0, "skipped": 0,
        "approval_required": False, "last_estimate": None, "outcome": outcome,
    }
    vrid = getattr(outcome, "visual_run_id", None)
    if not vrid:
        return summary
    configured = getattr(args, "max_followup_rounds", None)
    max_rounds = DEFAULT_MAX_FOLLOWUP_ROUNDS if configured is None else max(0, int(configured))
    if max_rounds == 0:
        return summary
    planner = VisualPlanner(db)
    vcfg = controller.vision_config
    for _ in range(max_rounds):
        # One planner pass per round: plan_effective_followups reports the raw
        # candidate count it already computed (stats["planned"]), so the same
        # inspection scan is never executed twice just for diagnostics.
        stats: dict = {}
        tasks = planner.plan_effective_followups(
            run_id, vrid, limit=getattr(args, "limit", None),
            context_pt=float(getattr(vcfg, "context_pt", 260.0) or 260.0),
            dpi=vcfg.dpi, max_pixels=vcfg.max_pixels,
            stats=stats,
        )
        candidates_planned = int(stats.get("planned", len(tasks)))
        summary["planned"] += candidates_planned
        summary["skipped"] += max(0, candidates_planned - len(tasks))
        if not tasks:
            break
        # Operator control: present the proposed round honestly *before* any
        # expansion, and never silently exceed an explicit follow-up task budget.
        # The estimate is grounded in this run's measured per-crop cost.
        estimate = planner.followup_estimate_for(
            run_id, vrid, tasks, stats=stats, max_rounds=max_rounds,
        )
        summary["last_estimate"] = estimate
        db.add_event(
            run_id,
            "visual_followup_estimate",
            json.dumps({
                "visual_run_id": vrid,
                "round": int(summary["rounds"]) + 1,
                "proposed_tasks": int(estimate["proposed_tasks"]),
                "by_kind": estimate["by_kind"],
                "estimated_incremental_cost": estimate["estimated_incremental_cost"],
                "already_incurred_cost": estimate["already_incurred_cost"],
                "rounds_remaining": estimate["rounds_remaining"],
            }),
        )
        approved_budget = getattr(args, "max_followup_tasks", None)
        if approved_budget is not None and summary["enqueued"] + len(tasks) > int(approved_budget):
            summary["approval_required"] = True
            db.add_event(
                run_id,
                "visual_followup_approval_required",
                json.dumps({
                    "visual_run_id": vrid,
                    "round": int(summary["rounds"]) + 1,
                    "proposed_tasks": int(len(tasks)),
                    "approved_budget": int(approved_budget),
                    "already_enqueued": int(summary["enqueued"]),
                    "estimated_incremental_cost": estimate["estimated_incremental_cost"],
                    "by_kind": estimate["by_kind"],
                }),
            )
            break
        inserted = controller.store.enqueue_tasks(vrid, run_id, tasks)
        if inserted <= 0:
            # Every useful region is already persisted: the follow-up frontier is
            # exhausted. Stop rather than re-running an identical inspection.
            break
        summary["rounds"] += 1
        summary["enqueued"] += inserted
        # Durable disclosure that the overall workload grew: the UI reads this to
        # distinguish the initial plan from the adaptive follow-ups (and never to
        # present a stale 100%). The detail is a structured JSON payload (not
        # human prose) so accounting is exact and cannot drift with wording.
        db.add_event(
            run_id,
            "visual_followup_enqueued",
            json.dumps({
                "visual_run_id": vrid,
                "enqueued": int(inserted),
                "round": int(summary["rounds"]),
            }),
        )
        outcome = controller.run(
            run_id,
            visual_run_id=vrid,
            phase=getattr(args, "phase", None) or outcome.phase,
            budget=_budget_from_args(args),
            limit=getattr(args, "limit", None),
            allow_unbounded=True,
            control=control,
            skills_enabled=bool(getattr(args, "skills", False)),
        )
        summary["outcome"] = outcome
        if outcome.status in ("blocked", "failed", "paused"):
            break
        if controller.store.task_counts(vrid).get(VTASK_PENDING, 0) == 0:
            break
    return summary


def _resolve_offline_responder(spec: str):
    """Resolve a DEV-only ``module:attr`` offline responder callable (fail closed)."""
    import importlib

    from bim_engine.v2_analysis_mode import AnalysisModeError

    module_name, sep, attr = str(spec or "").partition(":")
    if not sep or not module_name or not attr:
        raise AnalysisModeError(
            "the offline responder must be given as 'module:attr'"
        )
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # noqa: BLE001
        raise AnalysisModeError(
            f"the offline responder module {module_name!r} could not be imported: {exc}"
        ) from exc
    responder = getattr(module, attr, None)
    if not callable(responder):
        raise AnalysisModeError(
            f"the offline responder {spec!r} is not a callable"
        )
    return responder


def _resolve_live_provider(spec: str):
    """Resolve a DEV-only ``module:attr`` live-provider factory (fail closed).

    Python test seam only: it lets the engine's own integration tests exercise the
    *real* live-admission boundary (``is_live``/``requires_authorization``) with a
    deterministic, network-free provider. The desktop shell never forwards it; a
    real run builds the shipped DeepSeek provider instead.
    """
    import importlib

    from bim_engine.v2_analysis_mode import AnalysisModeError

    module_name, sep, attr = str(spec or "").partition(":")
    if not sep or not module_name or not attr:
        raise AnalysisModeError("the live test provider must be given as 'module:attr'")
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # noqa: BLE001
        raise AnalysisModeError(
            f"the live test provider module {module_name!r} could not be imported: {exc}"
        ) from exc
    factory = getattr(module, attr, None)
    if not callable(factory):
        raise AnalysisModeError(f"the live test provider {spec!r} is not a callable")
    return factory


def _run_v2_analysis(cfg, db, run_id: str, args) -> dict:
    """The visual step under the ``v2_engineering`` analysis mode (DEV-only).

    Runs the *integrated V2 engineering layer* — the same ingested run, the same
    database, the same durable lifecycle and the same review/reporting contract,
    but the V2 specialist/orchestrator synthesis with an evidence-driven visual
    read — instead of the V1 visual controller.

    Fail-closed boundaries (before any write or render):

    * the DEV gate must be set in this process (``BIM_V2_DEV=1``);
    * the data directory must be an explicitly authorized **synthetic** root and
      must not be a known installed/portable production root;
    * the run may not silently change analysis mode.

    No external provider is constructed here: an optional offline fixture is used,
    and its absence means no region is dispatched (deterministic synthesis only).
    Two DEV-only fixture seams exist and are mutually exclusive:

    * ``--offline-responses <file>`` — the **preferred**, structured response-file
      interface the desktop shell forwards (a versioned JSON document confined to
      an authorized synthetic root, bound to the run's source identities and
      validated against the provider-response schema); and
    * ``--offline-responder <module:attr>`` — the Python-only test seam used by the
      engine's own integration tests. It is never forwarded by the desktop shell
      (no arbitrary Python import is exposed to the application).

    The offline fixture mirrors the accepted Gate B workflow: an overview pass,
    then an evidence-driven localized escalation pass whose durable reuse means the
    overview is never re-transmitted.
    """
    from pathlib import Path as _Path

    from bim_engine.v2_analysis_mode import (
        ANALYSIS_MODE_V2_ENGINEERING,
        record_analysis_mode,
        select_analysis_mode,
    )
    from bim_engine.v2_dev_runtime import (
        InstrumentedMockProvider,
        V2DevError,
        aggregate_run_accounting,
        authorize_live_data_dir,
        authorize_production_data_dir,
        authorize_qualification_data_dir,
        authorize_synthetic_data_dir,
        run_v2_dev_analysis,
        validate_worker_pilot,
    )

    if not _v2_runtime_enabled():
        raise V2DevError(
            "the V2 engineering analysis runtime is disabled in this process; the "
            "installed release shell enables it for its own engine, and development "
            f"tests set {ENV_V2_DEV}=1"
        )

    _ensure_engine_on_path()

    # The explicit, content-bound operator consent for a **live** external
    # analysis, supplied only by the shell (server-side) via the process-scoped
    # ``BIM_V2_LIVE_CONSENT`` document. Absent = the ordinary offline/DEV path.
    # It is parsed first (pure, no write) so the data-directory authorization can
    # honour the DEV real-project trial root it binds — or, without it, stay
    # synthetic-only.
    from bim_engine.v2_live_consent import (
        V2LiveConsentError,
        build_live_provider,
        load_live_consent,
    )

    try:
        consent = load_live_consent()
    except V2LiveConsentError as exc:
        # A declared-but-invalid consent must fail closed; it must never silently
        # fall back to the offline fixture or to a live-without-consent read.
        raise V2DevError(str(exc)) from exc

    # Authorize every directory the pass writes to (the database's directory and
    # the configured data dir), failing closed before anything is touched. With a
    # valid live consent the project's own authorized data root is admitted (the
    # DEV real-project trial); without one only an authorized synthetic root is.
    db_dir = _Path(db.db_path).resolve().parent
    configured_data_dir = getattr(cfg, "data_dir", None)
    if _v2_qualification_enabled():
        # The isolated qualification runtime is local/offline by construction.
        # A live consent is refused rather than silently downgraded, so the
        # qualification candidate can never transmit content to a provider.
        if consent is not None:
            raise V2DevError(
                "live V2 is not available in the installed qualification runtime; "
                "the qualification review is local and offline only"
            )
        authorize_qualification_data_dir(db_dir)
        if configured_data_dir is not None:
            authorize_qualification_data_dir(configured_data_dir)
    elif _v2_production_enabled():
        # The installed release operates only on its canonical data root. A live
        # consent additionally binds the exact project directory; without one the
        # deterministic/native pass still runs on the release root.
        if consent is not None:
            authorize_live_data_dir(db_dir, consent)
            if configured_data_dir is not None:
                authorize_live_data_dir(configured_data_dir, consent)
        else:
            authorize_production_data_dir(db_dir)
            if configured_data_dir is not None:
                authorize_production_data_dir(configured_data_dir)
    elif consent is not None:
        authorize_live_data_dir(db_dir, consent)
        if configured_data_dir is not None:
            authorize_live_data_dir(configured_data_dir, consent)
    else:
        authorize_synthetic_data_dir(db_dir)
        if configured_data_dir is not None:
            authorize_synthetic_data_dir(configured_data_dir)

    resume = bool(getattr(args, "resume", False))
    # Stage 4C-2: validate the explicit worker count at the boundary, before any
    # run-state write or provider construction. An explicit 0/negative/non-integer
    # is refused rather than coerced to the sequential default; absence is 1.
    worker_pilot = validate_worker_pilot(
        getattr(args, "v2_worker_pilot", 1),
        allow_stress=bool(getattr(args, "v2_worker_stress", False)),
        config=cfg,
        env=os.environ,
    )
    # Record (or validate) the explicit mode before any work: a run may never
    # silently change mode, and a historical V1 run may not be reprocessed as V2.
    select_analysis_mode(db, run_id, ANALYSIS_MODE_V2_ENGINEERING, is_resume=resume)

    provider = None
    fixture_provenance = None
    authorization_provenance = None
    live_authorization = None
    dispatch_vision_config = None
    responder_spec = getattr(args, "offline_responder", None)
    responses_path = getattr(args, "offline_responses", None)
    live_provider_spec = getattr(args, "live_provider", None)
    if _v2_production_enabled() and (
        responder_spec or responses_path or live_provider_spec is not None
    ):
        # The DEV fixture/test-provider seams are never reachable from the
        # installed release, even if a local process sets one of their arguments.
        raise V2DevError(
            "the offline-fixture and test-provider seams are development-only; "
            "the installed release admits only the shipped live provider under a "
            "content-bound consent"
        )
    if responder_spec and responses_path:
        raise V2DevError(
            "provide at most one DEV offline fixture "
            "(--offline-responder or --offline-responses), not both"
        )

    if consent is not None:
        # No silent fallback between regimes: a live consent and an offline
        # fixture can never both be active, and a live run never happens without
        # the explicit content-bound consent.
        if responder_spec or responses_path:
            raise V2DevError(
                "a live V2 consent and a DEV offline fixture were both supplied; "
                "refusing an ambiguous dispatch path (no silent fallback)"
            )
        if live_provider_spec is not None:
            # DEV-only deterministic test seam. The provider must declare itself
            # live and match the consented provider kind; the consent binding is
            # verified at the backend provider boundary regardless.
            from bim_engine.constants import PROVIDER_DEEPSEEK
            from bim_engine.vision import VisionConfig

            factory = _resolve_live_provider(live_provider_spec)
            provider = factory()
            if not consent.permits_provider(provider):
                raise V2DevError(
                    "the DEV live test provider does not match the live consent "
                    "(must declare is_live and the consented provider kind)"
                )
            dispatch_vision_config = VisionConfig(
                provider=PROVIDER_DEEPSEEK,
                model=consent.model,
                authorized=True,
                collection_authorized=True,
                json_mode=True,
                thinking=False,
                max_retries=0,
            )
        else:
            # The shipped path: build the real DeepSeek provider from the process
            # credential. Never any network call here — the boundary dispatches
            # only after the content binding is verified.
            session = build_live_provider(consent)
            provider = session.provider
            dispatch_vision_config = session.vision_config
        live_authorization = consent
    elif live_provider_spec is not None:
        raise V2DevError(
            "a DEV live test provider was supplied without a live V2 consent; "
            "refusing to build a live provider without an explicit authorization"
        )
    elif responder_spec:
        responder = _resolve_offline_responder(responder_spec)
        provider = InstrumentedMockProvider(responses={}, responder=responder)
        fixture_provenance = {"kind": "offline_responder"}
    elif responses_path:
        # The structured response-file interface the normal desktop route forwards.
        # The loader re-enforces the DEV gate, the synthetic-root confinement and
        # the provider-response schema, and the binding check fails closed unless
        # the fixture is bound to this exact run's source/acquisition identities.
        from bim_engine.v2_offline_fixture import (
            load_offline_fixture,
            page_source_identities,
            verify_offline_fixture,
        )

        fixture = load_offline_fixture(responses_path)
        run_page_uids, run_source_fingerprints = page_source_identities(db, run_id)
        verify_offline_fixture(
            fixture,
            page_uids=run_page_uids,
            source_fingerprints=run_source_fingerprints,
        )
        provider = InstrumentedMockProvider(responses=dict(fixture.responses))
        fixture_provenance = fixture.to_provenance()

    if live_authorization is not None:
        # The authorized regime is an invariant of the live path: execute exactly
        # what the operator authorized (never an unapproved overview read).
        localized = bool(consent.localized_escalation)
        if not consent.scope.overview:
            # Crops-only consent: the whole-page overview pass is not authorized at
            # all, so it is never run (the localized pass is the only regime).
            escalations = (True,)
        else:
            escalations = (False, True) if localized else (False,)
    else:
        localized = bool(getattr(args, "v2_localized_escalation", False))
        # Exactly one pass when escalation is not requested: the overview pass. Only
        # add the second, evidence-driven localized escalation pass when it was
        # explicitly requested (a `(False, False)` tuple would run the overview twice
        # and misreport the run's work).
        escalations = (False, True) if localized else (False,)
    reports = []
    # A declared positive request ceiling is cumulative over the whole run, not
    # per pass: a bounded experiment cannot multiply its external requests by
    # running a second (localized) pass. The default (``None``) imposes no cap.
    ceiling_durable = None
    if live_authorization is not None and live_authorization.max_requests is not None:
        from bim_engine.v2_durable import V2DurableRun

        ceiling_durable = V2DurableRun(db, run_id)
    # The shell already chooses the bounded visual worker count for this step
    # (the same production default the V1 visual pass uses). V2 consumes that
    # choice; the ordinary user never selects a worker count.
    orchestrator_workers = max(
        1, min(int(getattr(args, "max_concurrency", None) or 1), 32)
    )
    for escalate_index, escalate in enumerate(escalations):
        pass_authorization = live_authorization
        if ceiling_durable is not None:
            from dataclasses import replace as _dc_replace

            already = ceiling_durable.provider_request_count()
            remaining = max(0, int(live_authorization.max_requests) - already)
            pass_authorization = _dc_replace(live_authorization, max_requests=remaining)
        reports.append(
            run_v2_dev_analysis(
                db, cfg, run_id, provider=provider, render=True,
                max_workers=orchestrator_workers,
                localized_escalation=escalate, persist_findings=True,
                live_authorization=pass_authorization,
                dispatch_vision_config=dispatch_vision_config,
                # The consent's whole-page permission is an invariant of a live
                # run: when it is not granted, a necessary region with no
                # localized crop is refused (left unresolved), never widened to a
                # whole-page render.
                allow_whole_page=(
                    consent.scope.overview if live_authorization is not None else True
                ),
                # The user's explicit Resume is validated by the engine against the
                # durable run/source identity; a plain start never silently resumes.
                resume=bool(resume and escalate_index == 0),
                # Stage 4C-2: explicit, development-only bounded provider
                # dispatch. The installed shell never supplies these arguments,
                # so the new concurrency defaults to 1 (sequential) there. The
                # count was validated above and is passed through unchanged.
                worker_pilot=worker_pilot,
                worker_pilot_stress=bool(
                    getattr(args, "v2_worker_stress", False)
                ),
            )
        )
        # A cooperative pause stops the whole job at the pass boundary: the
        # overview's committed work is preserved and the escalation pass is
        # deferred to the resume (no further provider request).
        if reports[-1].paused:
            break
    final = reports[-1]

    if live_authorization is not None:
        # Durable, non-confidential provenance: which authorization admitted the
        # live transmission and the exact source identity it was bound to.
        authorization_provenance = consent.to_provenance(
            content_fingerprint=final.content_fingerprint
        )

    # Usage/work accounting must span *every* executed pass. The overview and the
    # localized-escalation pass each report their own measured usage; the final
    # pass alone would report zero external requests whenever the escalation
    # reused the overview's committed reads. Genuinely new external requests and
    # durable reuse are summed separately, so a reused response is never counted
    # as newly billable and the first pass is never billed twice.
    accounting_model = getattr(dispatch_vision_config, "model", None) or (
        getattr(provider, "model", None) if provider is not None else None
    )
    # The durable ledger is authoritative for *cumulative* run totals. A
    # reuse-only resume (0 new provider calls) must still report the requests and
    # costs the run actually incurred; the current invocation is kept separately.
    from bim_engine.v2_durable import V2DurableRun

    durable_accounting = V2DurableRun(db, run_id).provider_accounting(
        model=accounting_model
    )
    accounting = aggregate_run_accounting(
        reports, model=accounting_model,
        durable_accounting=durable_accounting,
    )

    coverage = dict(final.question_coverage or {})
    all_open_questions = [
        {
            "question_id": str(q.get("question_id") or ""),
            "origin": str(q.get("origin") or ""),
            "status": str(q.get("status") or ""),
            "page_uid": q.get("page_uid"),
            "statement": str(q.get("statement") or "")[:280],
        }
        for q in final.open_questions
        if str(q.get("status") or "") == "open"
    ]
    # The event carries a bounded preview only. The complete canonical question
    # set is persisted by the V2 durable ledger (``v2_questions``) and is
    # retrievable independently, so nothing is lost to this presentation cap.
    open_questions = all_open_questions[:200]
    record_analysis_mode(
        db, run_id, ANALYSIS_MODE_V2_ENGINEERING,
        extra={
            "execution_status": final.execution_status,
            "engineering_complete": final.engineering_complete,
            "partial_coverage": final.partial_coverage,
            "provider_live": accounting["provider_live"],
            "live_requests": accounting["live_requests"],
            "provider_requests": accounting["provider_requests"],
            "cumulative_live_requests": accounting.get("cumulative_live_requests"),
            "cumulative_provider_requests": accounting.get(
                "cumulative_provider_requests"
            ),
            # Honest provenance: whether the readings came from a DEV offline
            # fixture. A synthetic-fixture finding must never be confused with a
            # real provider finding in a normal user project.
            "provider_fixture": fixture_provenance,
            # The content-bound operator authorization that admitted any live
            # external transmission (None when nothing was transmitted).
            "provider_authorization": authorization_provenance,
            # Measured usage/time/cost over *all* passes (reported, never an
            # arbitrary cap). `measured_cost_usd` is the provider-reported cost of
            # the measured reads; `estimated_cost_usd` is the conservative peak
            # upper bound over the same measured tokens — the two are distinct.
            "provider_usage": accounting["provider_usage"],
            "measured_cost_usd": accounting["measured_cost_usd"],
            "estimated_cost_usd": accounting["estimated_cost_usd"],
            "uncertain_cost_usd": accounting.get("uncertain_cost_usd"),
            "tentative_uncertain_cost_usd": accounting.get(
                "tentative_uncertain_cost_usd"
            ),
            "cost_unknown_attempts": accounting.get("cost_unknown_attempts"),
            "unknown_potentially_billable_attempts": accounting.get(
                "unknown_potentially_billable_attempts"
            ),
            "confirmed_response_attempts": accounting.get(
                "confirmed_response_attempts"
            ),
            "historical_failed_attempts": accounting.get(
                "historical_failed_attempts"
            ),
            "historical_uncertain_attempts": accounting.get(
                "historical_uncertain_attempts"
            ),
            "not_dispatched_attempts": accounting.get("not_dispatched_attempts"),
            "released_uncertain_attempts": accounting.get(
                "released_uncertain_attempts"
            ),
            "currently_unresolved_uncertain_requests": accounting.get(
                "currently_unresolved_uncertain_requests"
            ),
            "current_request_status": accounting.get("current_request_status"),
            "history_limited": accounting.get("history_limited"),
            "history_legacy_rows": accounting.get("history_legacy_rows"),
            "accounting_version": accounting.get("accounting_version"),
            "new_external_requests_invocation": accounting.get(
                "new_external_requests_invocation"
            ),
            "reused_results_invocation": accounting.get(
                "reused_results_invocation"
            ),
            "provider_accounting": accounting.get("durable"),
            "invocation": accounting.get("invocation"),
            "timings_ms": dict(final.timings_ms),
            "passes": len(reports),
            "unresolved_mandatory": int(coverage.get("unresolved_mandatory", 0) or 0),
            "unresolved_advisory": int(coverage.get("unresolved_advisory", 0) or 0),
            "open_questions": open_questions,
            "open_questions_total": len(all_open_questions),
            "open_questions_truncated": len(all_open_questions) > len(open_questions),
            "questions_total": int(getattr(final, "questions_total", 0) or 0),
            "comparisons": dict(getattr(final, "comparisons", {}) or {}),
        },
    )

    data = final.to_dict()
    # The run summary's work/usage accounting is the whole run, not the final
    # pass: a localized escalation that reused the overview's reads must not
    # report zero external requests while the durable ledger records five.
    data["provider_live"] = accounting["provider_live"]
    data["live_requests"] = accounting["live_requests"]
    data["provider_requests"] = accounting["provider_requests"]
    data["cumulative_live_requests"] = accounting.get("cumulative_live_requests")
    data["cumulative_provider_requests"] = accounting.get(
        "cumulative_provider_requests"
    )
    data["provider_outcomes"] = accounting["provider_outcomes"]
    data["provider_usage"] = accounting["provider_usage"]
    data["measured_cost_usd"] = accounting["measured_cost_usd"]
    data["uncertain_cost_usd"] = accounting.get("uncertain_cost_usd")
    data["tentative_uncertain_cost_usd"] = accounting.get(
        "tentative_uncertain_cost_usd"
    )
    data["cost_unknown_attempts"] = accounting.get("cost_unknown_attempts")
    data["unknown_potentially_billable_attempts"] = accounting.get(
        "unknown_potentially_billable_attempts"
    )
    data["confirmed_response_attempts"] = accounting.get(
        "confirmed_response_attempts"
    )
    data["historical_failed_attempts"] = accounting.get(
        "historical_failed_attempts"
    )
    data["historical_uncertain_attempts"] = accounting.get(
        "historical_uncertain_attempts"
    )
    data["not_dispatched_attempts"] = accounting.get("not_dispatched_attempts")
    data["released_uncertain_attempts"] = accounting.get(
        "released_uncertain_attempts"
    )
    data["currently_unresolved_uncertain_requests"] = accounting.get(
        "currently_unresolved_uncertain_requests"
    )
    data["current_request_status"] = accounting.get("current_request_status")
    data["history_limited"] = accounting.get("history_limited")
    data["history_legacy_rows"] = accounting.get("history_legacy_rows")
    data["accounting_version"] = accounting.get("accounting_version")
    data["new_external_requests_invocation"] = accounting.get(
        "new_external_requests_invocation"
    )
    data["reused_results_invocation"] = accounting.get(
        "reused_results_invocation"
    )
    data["provider_accounting"] = accounting.get("durable")
    # The current invocation's own activity (not the cumulative run totals).
    data["invocation"] = accounting.get("invocation")
    data["estimated_cost_usd"] = accounting["estimated_cost_usd"]
    data["step"] = "visual"
    data["run_id"] = run_id
    data["analysis_mode"] = ANALYSIS_MODE_V2_ENGINEERING
    # A cooperative Pause is a clean, resumable stop: the shell must not treat it
    # as a completed pass or a failure. The persisted durable status is
    # authoritative; this envelope only reports what this invocation observed.
    data["paused"] = bool(final.paused)
    data["run_status"] = final.run_status
    data["outstanding_tasks"] = int(final.outstanding_tasks)
    data["provider_uncertain"] = int(final.provider_uncertain)
    data["reused_results"] = int(final.reused_results)
    data["v2_passes"] = len(reports)
    # The complete list lives in the durable V2 question ledger; this payload is
    # an explicit, labelled preview.
    data["open_questions"] = open_questions
    data["open_questions_total"] = len(all_open_questions)
    data["open_questions_truncated"] = len(all_open_questions) > len(open_questions)
    return data


_PIPELINE_FUNCS = {
    "extract": _run_extract,
    "index": _run_index,
    "reconcile": _run_reconcile,
    "detect": _run_detect,
    "visual": _run_visual,
}


def cmd_pipeline(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    step = args.step
    if step not in _PIPELINE_FUNCS:
        return _fail(f"óþekkt skref: {step}", 2)
    # A production V2 visual step must be authorized against its canonical data
    # root *before* the database is opened/migrated. `_open` can create tables and
    # apply additive migrations, so an off-root V2 invocation must fail closed
    # before that write. The shell performs the same check before it starts the
    # whole job (including extract/index/detect); this is the engine-side half.
    if (
        step == "visual"
        and getattr(args, "analysis_mode", None) == "v2_engineering"
    ):
        _ensure_engine_on_path()
        from bim_engine.v2_dev_runtime import (
            V2DevError,
            authorize_production_data_dir,
            authorize_qualification_data_dir,
            production_enabled,
            qualification_enabled,
            require_runtime,
        )

        try:
            require_runtime()
            if production_enabled():
                authorize_production_data_dir(data_dir)
            elif qualification_enabled():
                authorize_qualification_data_dir(data_dir)
        except V2DevError as exc:
            return _fail(str(exc), 2, "v2_dev_refused")
    cfg, db = _open(data_dir, create=False, args=args)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        from bim_engine.controller import RunNotFoundError
        from bim_engine.v2_analysis_mode import AnalysisModeError

        if db.get_run(args.run_id) is None:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        try:
            if step == "extract":
                # Durable liveness evidence for the extraction worker. If this
                # process is killed, the lease heartbeat stops and the next
                # startup/project-open reconciliation can truthfully mark the
                # core run stopped/interrupted instead of leaving it `running`.
                # The lease carries no engineering result.
                from bim_engine.run_liveness import RunLease

                with RunLease(data_dir, args.run_id, step=step):
                    result = _PIPELINE_FUNCS[step](cfg, db, args.run_id, args)
            else:
                result = _PIPELINE_FUNCS[step](cfg, db, args.run_id, args)
        except RunNotFoundError:
            return _fail(f"greining fannst ekki: {args.run_id}", 4)
        except AnalysisModeError as exc:
            return _fail(str(exc), 2, "analysis_mode_refused")
        except Exception as exc:  # noqa: BLE001 - the V2 gate raises V2DevError
            from bim_engine.v2_dev_runtime import V2DevError

            if isinstance(exc, V2DevError):
                return _fail(str(exc), 2, "v2_dev_refused")
            raise
        return _ok(_pipeline_with_local_vlm(cfg, db, args, step, result))
    finally:
        db.close()


def cmd_visual_status(args: argparse.Namespace) -> int:
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    cfg, db = _open_ro(data_dir, args)
    try:
        # A V2 engineering run has no V1 visual-run row; its authoritative progress
        # is the durable V2 task ledger. The shell already polls this command, so
        # V2 progress is projected into the same shape without a second poller or a
        # UI redesign. The projection is read-only (it never creates a table).
        try:
            from bim_engine.v2_analysis_mode import effective_analysis_mode

            mode = effective_analysis_mode(db, args.run_id)
        except Exception:  # noqa: BLE001 - a legacy/corrupt record is not V2
            mode = "v1"
        if mode == "v2_engineering":
            from bim_engine.v2_dev_runtime import v2_progress_view

            projection = v2_progress_view(db, args.run_id)
            if projection is not None:
                return _ok(
                    _attach_core2_status(
                        db, args.run_id, dict(projection), merge_v2=True
                    )
                )

        from bim_engine.visual_controller import VisualController, VisualRunNotFoundError

        controller = VisualController(db, cfg, provider=None)
        try:
            status = controller.status(
                args.run_id,
                getattr(args, "visual_run_id", None),
                phase=getattr(args, "phase", None),
            )
            payload = dict(status)
            try:
                row = db.conn.execute(
                    "SELECT updated_at FROM visual_runs WHERE run_id = ? "
                    "ORDER BY rowid DESC LIMIT 1",
                    (args.run_id,),
                ).fetchone()
                payload["last_activity_at"] = (
                    str(row["updated_at"]) if row is not None else None
                )
            except sqlite3.OperationalError:
                payload["last_activity_at"] = None
            return _ok(
                _attach_core2_status(
                    db, args.run_id, payload, merge_v2=(mode == "v2_engineering")
                )
            )
        except VisualRunNotFoundError:
            return _ok(
                _attach_core2_status(
                    db, args.run_id, {"visual_run_id": None, "available": False},
                    merge_v2=(mode == "v2_engineering"),
                )
            )
    finally:
        db.close()


def _attach_core2_status(
    db, run_id: str, payload: dict, *, merge_v2: bool
) -> dict:
    """Attach occurrence reconciliation and merged completeness to a status poll.

    The visual payload remains authoritative for V2 task progress; this only adds
    the Core 2 input/page reconciliation and derives ``engineering_complete`` /
    ``complete`` without ever turning missing work into success.
    """

    try:
        from bim_engine.input_accountability import (
            merge_visual_completeness,
            reconcile_inputs,
        )

        reconciliation = reconcile_inputs(db, run_id)
        if merge_v2:
            payload["reconciliation"] = merge_visual_completeness(
                reconciliation, payload
            )
        else:
            reconciliation = dict(reconciliation)
            reconciliation["v2"] = {
                "status": None,
                "complete": False,
                "pending_tasks": 0,
                "running_tasks": 0,
                "failed_tasks": 0,
                "uncertain_tasks": 0,
            }
            reconciliation["v2_complete"] = False
            reconciliation["engineering_complete"] = bool(
                reconciliation.get("v1_complete")
            )
            reconciliation["complete"] = bool(
                reconciliation.get("processing_complete")
                and reconciliation.get("v1_complete")
            )
            payload["reconciliation"] = reconciliation
        payload["inventory"] = {
            "total_files": reconciliation["pdf_occurrences"],
            "total_pages": reconciliation["unique_evidence_pages"],
            "reconciliation": payload["reconciliation"],
        }
    except Exception as exc:  # noqa: BLE001 - never fabricate completeness
        payload["reconciliation"] = {
            "available": False,
            "reason": f"{exc.__class__.__name__}: {exc}",
            "complete": False,
            "processing_complete": False,
            "engineering_complete": False,
            "outstanding_work": None,
        }
    return payload


def cmd_visual_recover(args: argparse.Namespace) -> int:
    """Mark interrupted work recoverable after a stop/crash (no model call).

    For a V1 visual run, tasks left ``running`` by a killed process are reverted to
    a recoverable state. For a V2 engineering run, the durable ledger is recovered
    instead: deterministic rows are re-queued and provider rows that may have been
    transmitted without a response become explicitly ``uncertain`` (never replayed
    automatically). The mode is verified against the persisted run mode, so a V1
    run can never be recovered through the V2 path (or vice versa).
    """
    data_dir = _data_dir(args.data_dir)
    if not _db_path(data_dir).exists():
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        requested = getattr(args, "analysis_mode", None)
        try:
            from bim_engine.v2_analysis_mode import effective_analysis_mode

            mode = effective_analysis_mode(db, args.run_id)
        except Exception:  # noqa: BLE001
            mode = "v1"
        if requested and requested != mode:
            return _fail(
                f"run {args.run_id!r} is {mode!r}, not {requested!r}; refusing to "
                "recover it through a different analysis mode",
                2,
                "analysis_mode_refused",
            )
        if mode == "v2_engineering":
            from bim_engine.v2_dev_runtime import V2DevError, v2_dev_recover
            from bim_engine.v2_durable import V2DurableError

            try:
                return _ok(v2_dev_recover(db, args.run_id))
            except (V2DevError, V2DurableError) as exc:
                return _fail(str(exc), 2, "v2_dev_refused")

        from bim_engine.visual_controller import VisualController, VisualRunNotFoundError

        controller = VisualController(db, cfg, provider=None)
        try:
            return _ok(
                controller.recover_interrupted(
                    args.run_id,
                    getattr(args, "visual_run_id", None),
                    reason=str(getattr(args, "recover_reason", None) or "interrupted"),
                )
            )
        except VisualRunNotFoundError:
            return _ok(
                {"run_id": args.run_id, "visual_run_id": None, "recovered": 0}
            )
    finally:
        db.close()


def cmd_visual_control(args: argparse.Namespace) -> int:
    """Write or clear the durable cooperative-control request for a visual run.

    ``--action pause`` requests a graceful Pause (the running engine stops
    dispatching new work and settles in-flight tasks); ``--action clear`` removes
    any pending request (used before a Resume). The request is a small JSON file
    next to the engine data — never a database write — so it is safe to set while
    the engine holds the DB, and it survives an application/OS restart. No model
    call is made.
    """
    data_dir = _data_dir(args.data_dir)
    _ensure_engine_on_path()
    from bim_engine.visual_controller import AnalysisControl

    control = AnalysisControl.for_run(data_dir, args.run_id)
    action = args.action
    if action == "pause":
        if control.path is None:  # pragma: no cover - path is always derived
            return _fail("ekki tókst að ákvarða stýriskrá", 2)
        control.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"action": "pause", "requested_at": _utcnow_iso()}
        control.path.write_text(json.dumps(payload), encoding="utf-8")
    elif action == "clear":
        control.clear()
    return _ok(
        {
            "run_id": args.run_id,
            "action": action,
            "control_file": str(control.path) if control.path else None,
            "pending_action": control.requested_action(),
        }
    )


# ---------------------------------------------------------------------------
# V2 development runtime (DEV-only; inert unless BIM_V2_DEV=1)
#
# These commands expose the integrated V2 analysis (Phase 7) through the same
# bridge contract the Tauri shell already uses. They are deliberately:
#   * gated — every command fails closed unless the process sets BIM_V2_DEV=1;
#   * synthetic-only — every command fails closed unless the data directory is
#     an explicitly authorized synthetic root (BIM_V2_SYNTHETIC_ROOTS) and is not
#     the installed/portable production data root;
#   * mock-only — they never build a live provider, so no content is transmitted
#     and no cloud authorization is involved;
#   * honest — they return the engine's own execution-vs-coverage report, never a
#     fabricated "complete" verdict.
# ---------------------------------------------------------------------------

ENV_V2_DEV = "BIM_V2_DEV"
ENV_V2_PRODUCTION = "BIM_V2_PRODUCTION"
ENV_V2_QUALIFICATION = "BIM_V2_QUALIFICATION"


def _v2_dev_enabled() -> bool:
    return os.environ.get(ENV_V2_DEV, "").strip() == "1"


def _v2_production_enabled() -> bool:
    return os.environ.get(ENV_V2_PRODUCTION, "").strip() == "1"


def _v2_qualification_enabled() -> bool:
    return os.environ.get(ENV_V2_QUALIFICATION, "").strip() == "1"


def _v2_runtime_enabled() -> bool:
    return (
        _v2_dev_enabled()
        or _v2_production_enabled()
        or _v2_qualification_enabled()
    )


def _require_v2_lifecycle_data_dir(data_dir: Path) -> int | None:
    """Fail closed unless this process may operate on the run's data directory.

    Lifecycle/status/recovery commands are available in the installed production
    shell as well as in development: production must be enabled and the directory
    must be inside the canonical release root; development keeps the DEV gate and
    the synthetic-root allowlist.
    """
    _ensure_engine_on_path()
    from bim_engine.v2_dev_runtime import (
        V2DevError,
        authorize_production_data_dir,
        authorize_qualification_data_dir,
        authorize_synthetic_data_dir,
        production_enabled,
        qualification_enabled,
    )

    try:
        if production_enabled():
            authorize_production_data_dir(data_dir)
        elif qualification_enabled():
            authorize_qualification_data_dir(data_dir)
        else:
            authorize_synthetic_data_dir(data_dir)
    except V2DevError as exc:
        return _fail(str(exc), 2, "v2_dev_unauthorized_data_dir")
    return None


def _require_v2_synthetic_data_dir(data_dir: Path) -> int | None:
    """Fail closed unless ``data_dir`` is an authorized synthetic root.

    Returns the exit code (already emitted) when refused, or ``None`` when V2 may
    operate on the directory. Called before any database open, so a production or
    unknown directory is never touched.
    """
    _ensure_engine_on_path()
    from bim_engine.v2_dev_runtime import V2DevError, authorize_synthetic_data_dir

    try:
        authorize_synthetic_data_dir(data_dir)
    except V2DevError as exc:
        return _fail(str(exc), 2, "v2_dev_unauthorized_data_dir")
    return None


def cmd_v2_dev_run(args: argparse.Namespace) -> int:
    """Run the integrated V2 analysis for one already-ingested run (DEV only)."""
    if not _v2_dev_enabled():
        return _fail(
            f"V2 development runtime is disabled (set {ENV_V2_DEV}=1)",
            2, "v2_dev_disabled",
        )
    data_dir = _data_dir(args.data_dir)
    denied = _require_v2_synthetic_data_dir(data_dir)
    if denied is not None:
        return denied
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        _ensure_engine_on_path()
        from bim_engine.v2_analysis_mode import (
            ANALYSIS_MODE_V2_ENGINEERING,
            select_analysis_mode,
        )
        from bim_engine.v2_dev_runtime import (
            InstrumentedMockProvider,
            V2DevError,
            run_v2_dev_analysis,
            run_v2_dev_rounds,
            validate_worker_pilot,
        )

        # Stage 4C-2: validate the explicit worker count before recording the run
        # mode or doing any work. An explicit 0/negative/non-integer is refused;
        # it is not coerced to 1. Absence (or None) is the sequential default.
        worker_stress = bool(getattr(args, "worker_stress", False))
        try:
            worker_pilot = validate_worker_pilot(
                getattr(args, "worker_pilot", 1),
                allow_stress=worker_stress,
                config=cfg,
            )
        except V2DevError as exc:
            return _fail(str(exc), 2, "v2_dev_refused")

        # Record the run's analysis mode before any V2 work, exactly as the normal
        # V2 visual step does. Status/recovery are mode-aware and must never guess
        # from the presence of a table; a V1-recorded run cannot be switched to V2.
        try:
            select_analysis_mode(
                db, args.run_id, ANALYSIS_MODE_V2_ENGINEERING, is_resume=False
            )
        except Exception as exc:  # noqa: BLE001 - truthful refusal, no work started
            return _fail(str(exc), 2, "analysis_mode_refused")

        responses: dict = {}
        responses_raw = getattr(args, "responses", None)
        if responses_raw:
            path = Path(responses_raw).expanduser().resolve()
            if not path.is_file():
                return _fail(f"viðbragðsskrá fannst ekki: {path}", 2)
            try:
                responses = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                return _fail(f"ógilt viðbragðsskjal: {exc}", 2)
        provider = None
        if not getattr(args, "no_provider", False):
            provider = InstrumentedMockProvider(responses=responses)
        max_workers = max(1, int(getattr(args, "max_workers", None) or 1))
        rounds = int(getattr(args, "rounds", None) or 1)
        if rounds > 1:
            reports = run_v2_dev_rounds(
                db, cfg, args.run_id, provider=provider, max_rounds=rounds,
                max_workers=max_workers, worker_pilot=worker_pilot,
                worker_pilot_stress=worker_stress,
            )
            return _ok(
                {
                    "run_id": args.run_id,
                    "rounds": [r.to_dict() for r in reports],
                    "round_count": len(reports),
                }
            )
        report = run_v2_dev_analysis(
            db, cfg, args.run_id, provider=provider, max_workers=max_workers,
            render=not getattr(args, "no_render", False),
            worker_pilot=worker_pilot,
            worker_pilot_stress=worker_stress,
        )
        return _ok(report.to_dict())
    finally:
        db.close()


def cmd_v2_dev_status(args: argparse.Namespace) -> int:
    """Durable lifecycle status (no engine work, no provider call)."""
    if not _v2_runtime_enabled():
        return _fail(
            f"V2 runtime is disabled (set {ENV_V2_DEV}=1 in development)",
            2, "v2_dev_disabled",
        )
    data_dir = _data_dir(args.data_dir)
    denied = _require_v2_lifecycle_data_dir(data_dir)
    if denied is not None:
        return denied
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        _ensure_engine_on_path()
        from bim_engine.v2_dev_runtime import v2_dev_status

        return _ok(v2_dev_status(db, args.run_id))
    finally:
        db.close()


def cmd_v2_dev_recover(args: argparse.Namespace) -> int:
    """Crash recovery: re-queue in-flight V2 work (never touch committed work)."""
    if not _v2_runtime_enabled():
        return _fail(
            f"V2 runtime is disabled (set {ENV_V2_DEV}=1 in development)",
            2, "v2_dev_disabled",
        )
    data_dir = _data_dir(args.data_dir)
    denied = _require_v2_lifecycle_data_dir(data_dir)
    if denied is not None:
        return denied
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        _ensure_engine_on_path()
        from bim_engine.v2_dev_runtime import V2DevError, v2_dev_recover
        from bim_engine.v2_durable import V2DurableError

        try:
            return _ok(v2_dev_recover(db, args.run_id))
        except (V2DevError, V2DurableError) as exc:
            return _fail(str(exc), 2, "v2_dev_refused")
    finally:
        db.close()


def cmd_v2_dev_control(args: argparse.Namespace) -> int:
    """Pause / stop / cancel / resume / release-uncertain through the durable lifecycle."""
    if not _v2_runtime_enabled():
        return _fail(
            f"V2 runtime is disabled (set {ENV_V2_DEV}=1 in development)",
            2, "v2_dev_disabled",
        )
    data_dir = _data_dir(args.data_dir)
    denied = _require_v2_lifecycle_data_dir(data_dir)
    if denied is not None:
        return denied
    cfg, db = _open(data_dir, create=False)
    if db is None:
        return _fail(f"gagnagrunnur fannst ekki: {data_dir}", 3)
    try:
        _ensure_engine_on_path()
        from bim_engine.v2_dev_runtime import (
            V2DevError,
            v2_dev_cancel,
            v2_dev_pause,
            v2_dev_release_uncertain,
            v2_dev_resume,
            v2_dev_stop,
        )
        from bim_engine.v2_durable import V2DurableError

        action = args.action
        handlers = {
            "pause": v2_dev_pause,
            "stop": v2_dev_stop,
            "cancel": v2_dev_cancel,
            "resume": v2_dev_resume,
            "release-uncertain": lambda db, run_id: v2_dev_release_uncertain(
                db, run_id,
                request_fingerprint=str(
                    getattr(args, "request_fingerprint", None) or ""
                ),
                reason=str(getattr(args, "reason", None) or ""),
            ),
        }
        try:
            return _ok(handlers[action](db, args.run_id))
        except (V2DevError, V2DurableError) as exc:
            return _fail(str(exc), 5, "v2_dev_refused")
    finally:
        db.close()


def cmd_ai_connection_test(args: argparse.Namespace) -> int:
    """Bounded synthetic visual connection test for the configured provider.

    Sends ONE non-confidential synthetic image to prove that authentication,
    model reachability, image input and response parsing work. Never uses a
    project drawing. The credential is read from the environment (injected by
    the Rust shell) and is never echoed back.
    """
    _ensure_engine_on_path()
    from bim_engine.ai_connection import not_configured_result, run_connection_test
    from bim_engine.deepseek import DEEPSEEK_MODEL_ID
    from bim_engine.vision import VisionConfig, build_provider

    provider_name = getattr(args, "provider", None) or "deepseek"
    model = getattr(args, "model", None) or DEEPSEEK_MODEL_ID
    timeout_s = float(getattr(args, "timeout_s", None) or 60.0)
    vcfg = VisionConfig(
        provider=provider_name,
        model=model,
        authorized=True,            # this is an explicit, user-initiated test
        collection_authorized=True,  # synthetic fixture only, never project data
        thinking=False,             # deterministic short answer, no reasoning burn
        json_mode=True,
        max_output_tokens=256,
        timeout_s=timeout_s,
    )
    if not vcfg.api_key_present():
        return _ok(
            not_configured_result(model_requested=model, provider=provider_name).to_dict()
        )
    try:
        provider = build_provider(vcfg)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"{type(exc).__name__}: {exc}", 6)
    result = run_connection_test(provider, model_requested=model, timeout_s=timeout_s)
    return _ok(result.to_dict())


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bim_bridge")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Report environment and engine availability.").set_defaults(
        func=cmd_doctor
    )

    p_lf = sub.add_parser("list-folder", help="List PDFs in a folder (no DB write).")
    p_lf.add_argument("--path", required=True)
    p_lf.set_defaults(func=cmd_list_folder)

    p_runs = sub.add_parser("runs", help="List analysis runs in a data directory.")
    p_runs.add_argument("--data-dir", dest="data_dir", required=True)
    p_runs.set_defaults(func=cmd_runs)

    p_rs = sub.add_parser("run-status", help="Run status and coverage counters.")
    p_rs.add_argument("--data-dir", dest="data_dir", required=True)
    p_rs.add_argument("--run-id", dest="run_id", required=True)
    p_rs.set_defaults(func=cmd_run_status)

    p_rr = sub.add_parser(
        "run-recover",
        help=(
            "Reconcile a stale running core run from its durable worker lease "
            "(no engineering data is changed)."
        ),
    )
    p_rr.add_argument("--data-dir", dest="data_dir", required=True)
    p_rr.add_argument("--run-id", dest="run_id", required=True)
    p_rr.add_argument(
        "--outcome",
        dest="outcome",
        default="probe",
        choices=["probe", "completed", "stopped", "interrupted", "failed"],
        help="How the shell job ended (probe = startup/project-open check).",
    )
    p_rr.add_argument(
        "--stale-after",
        dest="stale_after",
        type=float,
        default=90.0,
        help="Seconds after which a worker heartbeat is considered stale.",
    )
    p_rr.set_defaults(func=cmd_run_recover)

    p_rss = sub.add_parser(
        "run-source-status",
        help="Read-only manifest reconciliation (current/changed/missing/unavailable).",
    )
    p_rss.add_argument("--data-dir", dest="data_dir", required=True)
    p_rss.add_argument("--run-id", dest="run_id", required=True)
    p_rss.set_defaults(func=cmd_run_source_status)

    p_rc = sub.add_parser("review-contract", help="Drawing Review workspace contract.")
    p_rc.add_argument("--data-dir", dest="data_dir", required=True)
    p_rc.add_argument("--run-id", dest="run_id", required=True)
    p_rc.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_rc.add_argument("--locale", default="is", choices=["is", "en"])
    p_rc.set_defaults(func=cmd_review_contract)

    p_ra = sub.add_parser(
        "review-assistant", help="Grounded Icelandic question over one review."
    )
    p_ra.add_argument("--data-dir", dest="data_dir", required=True)
    p_ra.add_argument("--run-id", dest="run_id", required=True)
    p_ra.add_argument("--question", required=True)
    p_ra.add_argument("--locale", default="is", choices=["is", "en"])
    p_ra.add_argument("--project-id", dest="project_id", default=None)
    p_ra.add_argument(
        "--context-json",
        dest="context_json",
        default=None,
        help="Optional selected finding/comparison context, validated by the engine.",
    )
    p_ra.set_defaults(func=cmd_review_assistant)

    p_rai = sub.add_parser(
        "review-assistant-info", help="Supported assistant questions (no data read)."
    )
    p_rai.add_argument("--locale", default="is", choices=["is", "en"])
    p_rai.set_defaults(func=cmd_review_assistant_info)

    p_de = sub.add_parser("drawing-evidence", help="Drawing Evidence Locator contract.")
    p_de.add_argument("--data-dir", dest="data_dir", required=True)
    p_de.add_argument("--run-id", dest="run_id", required=True)
    p_de.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_de.add_argument("--phase3-only", dest="phase3_only", action="store_true")
    p_de.add_argument("--visual-only", dest="visual_only", action="store_true")
    p_de.set_defaults(func=cmd_drawing_evidence)

    p_da = sub.add_parser(
        "dimension-annotations",
        help="DEV-only general dimension-annotation evidence (read-only).",
    )
    p_da.add_argument("--data-dir", dest="data_dir", required=True)
    p_da.add_argument("--run-id", dest="run_id", required=True)
    p_da.add_argument("--page-uid", dest="page_uid", default=None)
    p_da.add_argument("--status", dest="status", default=None)
    p_da.add_argument("--limit", dest="limit", type=int, default=None)
    p_da.add_argument(
        "--dev-inspection",
        dest="dev_inspection",
        action="store_true",
        help="Required DEV-only gate; the production shell never passes it.",
    )
    p_da.set_defaults(func=cmd_dimension_annotations)

    p_vr = sub.add_parser(
        "view-references",
        help="Printed view-to-view reference and drawing-set review (read-only).",
    )
    p_vr.add_argument("--data-dir", dest="data_dir", required=True)
    p_vr.add_argument("--run-id", dest="run_id", required=True)
    p_vr.add_argument(
        "--dev-inspection",
        dest="dev_inspection",
        action="store_true",
        help="Legacy compatibility flag; read-only inspection is no longer DEV-gated.",
    )
    p_vr.set_defaults(func=cmd_view_references)

    p_rr = sub.add_parser(
        "review-report",
        help="Generate the professional Icelandic PDF review report (read-only).",
    )
    p_rr.add_argument("--data-dir", dest="data_dir", required=True)
    p_rr.add_argument("--run-id", dest="run_id", required=True)
    p_rr.add_argument("--out", dest="out", required=True)
    p_rr.add_argument(
        "--scope", default="confirmed",
        choices=["confirmed", "reviewed", "reviewed_incl_stale", "all"],
    )
    p_rr.add_argument("--include-confirmed", dest="include_confirmed",
                      action="store_true", default=None)
    p_rr.add_argument("--exclude-confirmed", dest="include_confirmed",
                      action="store_false", default=None)
    p_rr.add_argument("--include-investigation", dest="include_investigation",
                      action="store_true", default=None)
    p_rr.add_argument("--exclude-investigation", dest="include_investigation",
                      action="store_false", default=None)
    p_rr.add_argument("--include-unreviewed", dest="include_unreviewed",
                      action="store_true", default=None)
    p_rr.add_argument("--exclude-unreviewed", dest="include_unreviewed",
                      action="store_false", default=None)
    p_rr.add_argument("--include-rejected", dest="include_rejected",
                      action="store_true", default=None)
    p_rr.add_argument("--exclude-rejected", dest="include_rejected",
                      action="store_false", default=None)
    p_rr.add_argument("--include-stale", dest="include_stale",
                      action="store_true", default=None)
    p_rr.add_argument("--exclude-stale", dest="include_stale",
                      action="store_false", default=None)
    p_rr.add_argument("--include-history", dest="include_history", action="store_true")
    p_rr.add_argument("--no-evidence", dest="include_evidence",
                      action="store_false", default=True)
    p_rr.add_argument("--no-approximate-evidence", dest="include_approximate_evidence",
                      action="store_false", default=True)
    p_rr.add_argument("--project-name", dest="project_name", default=None)
    p_rr.add_argument("--project-number", dest="project_number", default=None)
    p_rr.add_argument("--discipline", dest="discipline", default=None)
    p_rr.add_argument("--client", dest="client", default=None)
    p_rr.add_argument("--stage", dest="stage", default=None)
    p_rr.add_argument("--work-package", dest="work_package", default=None)
    p_rr.add_argument("--report-revision", dest="report_revision", default=None)
    p_rr.add_argument("--generated-by", dest="generated_by", default=None)
    p_rr.add_argument("--company", dest="company", default=None)
    p_rr.add_argument("--logo", dest="logo", default=None)
    p_rr.add_argument(
        "--template", dest="template", default="default",
        choices=["default", "verkis"],
        help="Presentation template: neutral (default) or Verkís-branded.",
    )
    p_rr.add_argument(
        "--report-kind", dest="report_kind", default="detailed",
        choices=["management", "detailed"],
        help="Reporting experience: concise management overview or detailed review.",
    )
    p_rr.add_argument("--report-title", dest="report_title", default=None)
    p_rr.add_argument("--locale", default="is", choices=["is", "en"])
    p_rr.add_argument("--project-root", dest="project_root", default=None)
    p_rr.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_rr.set_defaults(func=cmd_review_report)

    p_rv = sub.add_parser(
        "review-finding",
        help="Validated, audited human review write for a Phase 3 finding.",
    )
    p_rv.add_argument("--data-dir", dest="data_dir", required=True)
    p_rv.add_argument("--run-id", dest="run_id", required=True)
    p_rv.add_argument("--finding-id", dest="finding_id", type=int, required=True)
    p_rv.add_argument("--status", required=True)
    p_rv.add_argument("--note", default=None)
    p_rv.add_argument("--expected-revision", dest="expected_revision", type=int, default=None)
    p_rv.set_defaults(func=cmd_review_finding)

    p_rvv = sub.add_parser(
        "review-visual-finding",
        help="Validated, audited human review write for a visual finding.",
    )
    p_rvv.add_argument("--data-dir", dest="data_dir", required=True)
    p_rvv.add_argument("--run-id", dest="run_id", required=True)
    p_rvv.add_argument("--visual-finding-id", dest="visual_finding_id", type=int, required=True)
    p_rvv.add_argument("--status", required=True)
    p_rvv.add_argument("--note", default=None)
    p_rvv.add_argument("--expected-revision", dest="expected_revision", type=int, default=None)
    p_rvv.set_defaults(func=cmd_review_visual_finding)

    p_rvb = sub.add_parser(
        "review-findings-bulk",
        help="Atomically apply one reviewer decision to explicitly identified findings.",
    )
    p_rvb.add_argument("--data-dir", dest="data_dir", required=True)
    p_rvb.add_argument("--run-id", dest="run_id", required=True)
    p_rvb.add_argument("--status", required=True)
    p_rvb.add_argument("--note", default=None)
    p_rvb.add_argument("--request-file", dest="request_file", required=True)
    p_rvb.set_defaults(func=cmd_review_findings_bulk)

    p_rh = sub.add_parser(
        "review-history",
        help="Read the append-only human review history for a finding.",
    )
    p_rh.add_argument("--data-dir", dest="data_dir", required=True)
    p_rh.add_argument("--run-id", dest="run_id", required=True)
    p_rh.add_argument("--kind", required=True, choices=sorted(_REVIEW_KIND_ALIASES))
    p_rh.add_argument("--finding-id", dest="finding_id", type=int, required=True)
    p_rh.set_defaults(func=cmd_review_history)

    # G5A in-app technical-drafter qualification. `--decisions` is an
    # append-only JSONL sidecar owned by the application, never the review DB.
    p_qp = sub.add_parser(
        "qualification-package",
        help="Neutral G5 tasks and evidence anchors for one verified run (read-only).",
    )
    p_qp.add_argument("--data-dir", dest="data_dir", required=True)
    p_qp.add_argument("--run-id", dest="run_id", required=True)
    p_qp.add_argument("--decisions", required=True)
    p_qp.set_defaults(func=cmd_qualification_package)

    p_qi = sub.add_parser(
        "qualification-interpretation",
        help="Explicitly reveal the engine interpretation for one G5 task.",
    )
    p_qi.add_argument("--data-dir", dest="data_dir", required=True)
    p_qi.add_argument("--run-id", dest="run_id", required=True)
    p_qi.add_argument("--task", required=True)
    p_qi.set_defaults(func=cmd_qualification_interpretation)

    p_qd = sub.add_parser(
        "qualification-draft",
        help="Append partial reviewer progress to the qualification sidecar.",
    )
    p_qd.add_argument("--data-dir", dest="data_dir", required=True)
    p_qd.add_argument("--run-id", dest="run_id", required=True)
    p_qd.add_argument("--task", required=True)
    p_qd.add_argument("--decisions", required=True)
    p_qd.add_argument("--input-file", dest="input_file", required=True)
    p_qd.add_argument(
        "--synthetic-test",
        dest="synthetic_test",
        action="store_true",
        help="Mark the record as synthetic/test; never counted as a human case.",
    )
    p_qd.set_defaults(func=cmd_qualification_draft)

    p_qr = sub.add_parser(
        "qualification-record",
        help="Append a human qualification decision to the sidecar.",
    )
    p_qr.add_argument("--data-dir", dest="data_dir", required=True)
    p_qr.add_argument("--run-id", dest="run_id", required=True)
    p_qr.add_argument("--task", required=True)
    p_qr.add_argument("--decisions", required=True)
    p_qr.add_argument("--input-file", dest="input_file", required=True)
    p_qr.add_argument(
        "--synthetic-test",
        dest="synthetic_test",
        action="store_true",
        help="Mark the record as synthetic/test; never counted as a human case.",
    )
    p_qr.set_defaults(func=cmd_qualification_record)

    p_qt = sub.add_parser(
        "qualification-trial",
        help="Append a manual/assisted trial measurement to the sidecar.",
    )
    p_qt.add_argument("--data-dir", dest="data_dir", required=True)
    p_qt.add_argument("--run-id", dest="run_id", required=True)
    p_qt.add_argument("--task", required=True)
    p_qt.add_argument("--decisions", required=True)
    p_qt.add_argument("--input-file", dest="input_file", required=True)
    p_qt.add_argument(
        "--synthetic-test",
        dest="synthetic_test",
        action="store_true",
        help="Mark the record as synthetic/test; never counted as a human case.",
    )
    p_qt.set_defaults(func=cmd_qualification_trial)

    p_qs = sub.add_parser(
        "qualification-status",
        help="Read the per-task qualification status for one run.",
    )
    p_qs.add_argument("--data-dir", dest="data_dir", required=True)
    p_qs.add_argument("--run-id", dest="run_id", required=True)
    p_qs.add_argument("--decisions", required=True)
    p_qs.set_defaults(func=cmd_qualification_status)

    p_qe = sub.add_parser(
        "qualification-export",
        help="Build a sanitized completed/pending qualification summary.",
    )
    p_qe.add_argument("--data-dir", dest="data_dir", required=True)
    p_qe.add_argument("--run-id", dest="run_id", required=True)
    p_qe.add_argument("--decisions", required=True)
    p_qe.add_argument("--out", default=None)
    p_qe.set_defaults(func=cmd_qualification_export)

    p_ud = sub.add_parser(
        "upgrade-database",
        help="Explicitly migrate a project database to the engine schema (write).",
    )
    p_ud.add_argument("--data-dir", dest="data_dir", required=True)
    p_ud.set_defaults(func=cmd_upgrade_database)

    p_rf = sub.add_parser("resolve-file", help="Safely resolve/relink a source PDF.")
    p_rf.add_argument("--data-dir", dest="data_dir", required=True)
    p_rf.add_argument("--run-id", dest="run_id", required=True)
    p_rf.add_argument("--rel-path", dest="rel_path", required=True)
    p_rf.add_argument("--relink-to", dest="relink_to", default=None)
    p_rf.add_argument("--project-root", dest="project_root", default=None)
    p_rf.set_defaults(func=cmd_resolve_file)

    p_sc = sub.add_parser("scan", help="Register a drawing folder as a new run.")
    p_sc.add_argument("--data-dir", dest="data_dir", required=True)
    p_sc.add_argument("--source", required=True)
    p_sc.add_argument("--notes", default=None)
    p_sc.set_defaults(func=cmd_scan)

    p_lf2 = sub.add_parser("inspect-folder", help="Inspect a drawing folder (no DB write).")
    p_lf2.add_argument("--path", required=True)
    p_lf2.set_defaults(func=cmd_inspect_folder)

    p_ocs = sub.add_parser(
        "ocr-status",
        help="Report local pinned OCR/model/backend readiness (no inference, no DB write).",
    )
    p_ocs.add_argument("--data-dir", dest="data_dir", default=None)
    p_ocs.add_argument("--offline-full-review", dest="offline_full_review", action="store_true")
    p_ocs.add_argument("--offline-ocr", dest="offline_ocr", action="store_true")
    p_ocs.add_argument("--ocr-model-dir", dest="ocr_model_dir", default=None)
    p_ocs.set_defaults(func=cmd_ocr_status)

    p_svs = sub.add_parser(
        "services-status",
        help="Report readiness of every local analysis service (no inference, no DB write).",
    )
    p_svs.add_argument("--data-dir", dest="data_dir", default=None)
    p_svs.add_argument("--offline-full-review", dest="offline_full_review", action="store_true")
    p_svs.add_argument("--offline-ocr", dest="offline_ocr", action="store_true")
    p_svs.add_argument("--ocr-model-dir", dest="ocr_model_dir", default=None)
    p_svs.set_defaults(func=cmd_services_status)

    p_lvs = sub.add_parser(
        "local-vlm-status",
        help="Report local visual-assistance readiness (no inference, no DB write).",
    )
    p_lvs.add_argument("--data-dir", dest="data_dir", default=None)
    p_lvs.add_argument("--offline-full-review", dest="offline_full_review", action="store_true")
    p_lvs.add_argument("--local-vlm", dest="local_vlm", action="store_true")
    p_lvs.add_argument("--local-vlm-manifest", dest="local_vlm_manifest", default=None)
    p_lvs.add_argument("--verify-hashes", dest="verify_hashes", action="store_true")
    p_lvs.set_defaults(func=cmd_local_vlm_status)

    p_lva = sub.add_parser(
        "vlm-assist",
        help="Run the bounded advisory local-VLM pass for an existing run.",
    )
    p_lva.add_argument("--data-dir", dest="data_dir", required=True)
    p_lva.add_argument("--run-id", dest="run_id", required=True)
    p_lva.add_argument("--offline-full-review", dest="offline_full_review", action="store_true")
    p_lva.add_argument("--local-vlm", dest="local_vlm", action="store_true")
    p_lva.add_argument("--local-vlm-manifest", dest="local_vlm_manifest", default=None)
    p_lva.add_argument("--max-tasks", dest="max_tasks", type=int, default=None)
    p_lva.add_argument("--no-cache", dest="no_cache", action="store_true")
    p_lva.set_defaults(func=cmd_vlm_assist)

    p_pm = sub.add_parser("project-metadata", help="Local title-block project metadata draft.")
    p_pm.add_argument("--source", required=True)
    p_pm.add_argument("--limit", type=int, default=8)
    p_pm.add_argument("--profile", default=None)
    p_pm.add_argument(
        "--ocr",
        action="store_true",
        help="Fill missing title-block fields with the pinned local OCR engine (no provider).",
    )
    p_pm.add_argument(
        "--ocr-model-dir",
        dest="ocr_model_dir",
        default=None,
        help="Local pinned OCR model directory (never downloaded).",
    )
    p_pm.add_argument("--out", default=None)
    p_pm.add_argument("--locale", default="is", choices=["is", "en"])
    p_pm.set_defaults(func=cmd_project_metadata)

    p_pma = sub.add_parser(
        "project-metadata-ai",
        help="Local draft plus optional authorized DeepSeek visual refinement.",
    )
    p_pma.add_argument("--source", required=True)
    p_pma.add_argument("--limit", type=int, default=8)
    p_pma.add_argument("--profile", default=None)
    p_pma.add_argument(
        "--ocr",
        action="store_true",
        help="Fill missing title-block fields with the pinned local OCR engine (no provider).",
    )
    p_pma.add_argument(
        "--ocr-model-dir",
        dest="ocr_model_dir",
        default=None,
        help="Local pinned OCR model directory (never downloaded).",
    )
    p_pma.add_argument("--out", default=None)
    p_pma.add_argument("--provider", default=None)
    p_pma.add_argument("--model", default=None)
    p_pma.add_argument("--authorize", action="store_true")
    p_pma.add_argument("--authorize-collection", dest="authorize_collection", action="store_true")
    p_pma.add_argument(
        "--thinking",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable/disable provider reasoning for the refinement call.",
    )
    p_pma.add_argument("--reasoning-effort", dest="reasoning_effort", default=None)
    p_pma.add_argument("--provider-retries", dest="provider_retries", type=int, default=None)
    p_pma.add_argument("--max-crops", dest="max_crops", type=int, default=None)
    p_pma.add_argument("--dpi", type=float, default=None)
    p_pma.add_argument("--timeout", dest="timeout_s", type=float, default=None)
    p_pma.add_argument("--locale", default="is", choices=["is", "en"])
    p_pma.set_defaults(func=cmd_project_metadata_ai)

    p_pl = sub.add_parser("pipeline", help="Run one engine pipeline step (in-process).")
    p_pl.add_argument("--data-dir", dest="data_dir", required=True)
    p_pl.add_argument("--run-id", dest="run_id", required=True)
    p_pl.add_argument("--step", required=True, choices=sorted(PIPELINE_STEPS))
    p_pl.add_argument("--limit", type=int, default=None)
    p_pl.add_argument("--phase", default=None)
    p_pl.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_pl.add_argument("--resume", action="store_true")
    # Core 2 typed offline-review configuration. The desktop shell forwards these
    # only for an explicit full review; the installed frozen build still refuses
    # OCR without the qualification marker.
    p_pl.add_argument(
        "--offline-full-review",
        dest="offline_full_review",
        action="store_true",
        help=(
            "Enable the canonical full offline engineering profile: accepted "
            "deterministic V1 native comparison + local OCR fusion + OCR-assisted "
            "V1 comparison. No provider is selected."
        ),
    )
    p_pl.add_argument(
        "--offline-ocr",
        dest="offline_ocr",
        action="store_true",
        help="Explicitly request the local OCR path (still build-gated when frozen).",
    )
    p_pl.add_argument(
        "--native-dimension-comparison",
        dest="native_dimension_comparison",
        action="store_true",
        help="Enable the accepted deterministic V1 type-level comparison.",
    )
    p_pl.add_argument(
        "--ocr-model-dir",
        dest="ocr_model_dir",
        default=None,
        help="Local pinned OCR model directory (never downloaded).",
    )
    p_pl.add_argument(
        "--local-vlm",
        dest="local_vlm",
        action="store_true",
        help=(
            "Enable bounded local visual assistance (loopback llama.cpp) for "
            "unresolved associations. Advisory only: no comparison/finding is "
            "created and no cloud provider is used."
        ),
    )
    p_pl.add_argument(
        "--local-vlm-manifest",
        dest="local_vlm_manifest",
        default=None,
        help="Verified local model manifest (development assets; never downloaded).",
    )
    p_pl.add_argument(
        "--local-vlm-max-tasks",
        dest="local_vlm_max_tasks",
        type=int,
        default=None,
    )
    p_pl.add_argument("--dry-run", dest="dry_run", action="store_true")
    p_pl.add_argument("--authorize", action="store_true")
    p_pl.add_argument("--authorize-collection", dest="authorize_collection", action="store_true")
    p_pl.add_argument("--provider", default=None)
    p_pl.add_argument("--model", default=None)
    p_pl.add_argument("--base-url", dest="base_url", default=None)
    p_pl.add_argument("--image-detail", dest="image_detail", default=None)
    p_pl.add_argument("--reasoning-effort", dest="reasoning_effort", default=None)
    p_pl.add_argument("--provider-retries", dest="provider_retries", type=int, default=None)
    p_pl.add_argument("--dpi", type=float, default=None)
    p_pl.add_argument("--max-pixels", dest="max_pixels", type=int, default=None)
    p_pl.add_argument("--timeout", dest="timeout_s", type=float, default=None)
    p_pl.add_argument("--max-output-tokens", dest="max_output_tokens", type=int, default=None)
    p_pl.add_argument("--no-adaptive-tiling", dest="no_adaptive_tiling", action="store_true")
    p_pl.add_argument("--max-tasks", dest="max_tasks", type=int, default=None)
    p_pl.add_argument("--max-pages", dest="max_pages", type=int, default=None)
    p_pl.add_argument("--max-images", dest="max_images", type=int, default=None)
    p_pl.add_argument("--max-input-tokens", dest="max_input_tokens", type=int, default=None)
    p_pl.add_argument("--max-budget-output-tokens", dest="max_budget_output_tokens", type=int, default=None)
    p_pl.add_argument("--max-cost", dest="max_cost", type=float, default=None)
    p_pl.add_argument("--max-requests", dest="max_requests", type=int, default=None)
    p_pl.add_argument(
        "--allow-unbounded",
        dest="allow_unbounded",
        action="store_true",
        help=(
            "Run the visual step to its natural end without requiring a "
            "task/cost ceiling. Only the app (after recorded cloud consent) "
            "sets this; never a disguised budget."
        ),
    )
    p_pl.add_argument(
        "--max-followup-rounds",
        dest="max_followup_rounds",
        type=int,
        default=None,
        help="Cap on targeted higher-resolution follow-up rounds (default 2).",
    )
    p_pl.add_argument(
        "--max-followup-tasks",
        dest="max_followup_tasks",
        type=int,
        default=None,
        help=(
            "Operator-approved ceiling on the TOTAL higher-resolution follow-up "
            "tasks a run may enqueue. When a proposed round would exceed it, the "
            "round is not enqueued: a `visual_followup_estimate` and a "
            "`visual_followup_approval_required` event are recorded and the "
            "proposed workload/cost is returned for an approval decision. Unset "
            "means no additional follow-up ceiling is applied."
        ),
    )
    p_pl.add_argument(
        "--max-concurrency",
        dest="max_concurrency",
        type=int,
        default=None,
        help=(
            "Bounded number of independent visual tasks executed concurrently "
            "(default 1 = deterministic serial baseline). Independent tasks run "
            "in parallel within a priority band; ordering between bands is "
            "preserved so no task starts before its required inputs exist."
        ),
    )
    p_pl.add_argument(
        "--skills",
        dest="skills",
        action="store_true",
        help=(
            "Enable the Phase 8 Engineering Skills stage for a NEW visual run "
            "(versioned dimension-consistency and evidence-validation analysis). "
            "The choice is recorded on the visual run; a run created without it "
            "(including every historical/stopped run) is never retroactively "
            "processed by a newer skill version."
        ),
    )
    p_pl.add_argument(
        "--analysis-mode",
        dest="analysis_mode",
        default=None,
        help=(
            "Explicit analysis mode. Absent/`v1` = the shipped V1 pipeline "
            "(default). `v2_engineering` = the integrated V2 engineering review "
            "(DEV-only: requires BIM_V2_DEV=1 and an authorized synthetic data "
            "root; the real provider stays disabled). The selected mode is "
            "recorded on the run and a run may never silently change mode."
        ),
    )
    p_pl.add_argument(
        "--v2-worker-pilot",
        dest="v2_worker_pilot",
        type=int,
        default=1,
        help=(
            "Stage 4C-2 DEV-only bounded concurrent V2 provider-dispatch worker "
            "count. Default 1 (sequential). Authorized pilot counts are 2 and 4; "
            "they require BIM_V2_DEV=1 and an authorized synthetic data root. The "
            "installed desktop shell never forwards this argument."
        ),
    )
    p_pl.add_argument(
        "--v2-worker-stress",
        dest="v2_worker_stress",
        action="store_true",
        help=(
            "Permit an explicit synthetic-only stress worker count above 4 "
            "(capped at 8). DEV-only; never forwarded by the installed shell."
        ),
    )
    p_pl.add_argument(
        "--offline-responder",
        dest="offline_responder",
        default=None,
        help=(
            "DEV-only offline provider fixture seam (`module:attr`). Only honoured "
            "in the V2 engineering mode; the module must expose a callable "
            "`responder(request) -> str`. No network access is ever made; absent "
            "means the V2 pass dispatches nothing (deterministic synthesis only). "
            "Python test seam only; the desktop shell never forwards it."
        ),
    )
    p_pl.add_argument(
        "--offline-responses",
        dest="offline_responses",
        default=None,
        help=(
            "DEV-only structured provider-response fixture file (JSON). Only "
            "honoured in the V2 engineering mode, requires BIM_V2_DEV=1, and must "
            "resolve inside an authorized synthetic root; it is schema-validated and "
            "bound to the run's source identities. This is the fixture the normal "
            "desktop analysis route forwards. No network access is ever made; absent "
            "means the V2 pass dispatches nothing (deterministic synthesis only)."
        ),
    )
    p_pl.add_argument(
        "--live-provider",
        dest="live_provider",
        default=None,
        help=(
            "DEV-only deterministic live-provider factory seam (`module:attr`). "
            "Only honoured in the V2 engineering mode AND only together with a "
            "live consent; the returned provider must declare itself live and match "
            "the consented provider kind. Python test seam only; the desktop shell "
            "never forwards it (a real run builds the shipped DeepSeek provider)."
        ),
    )
    p_pl.add_argument(
        "--v2-localized-escalation",
        dest="v2_localized_escalation",
        action="store_true",
        help=(
            "DEV-only: enable the evidence-driven localized crop escalation in the "
            "integrated V2 pass (the accepted Gate B workflow). Ignored outside the "
            "V2 engineering mode."
        ),
    )
    p_pl.set_defaults(func=cmd_pipeline)

    p_vs = sub.add_parser("visual-status", help="Visual task/budget/coverage status.")
    p_vs.add_argument("--data-dir", dest="data_dir", required=True)
    p_vs.add_argument("--run-id", dest="run_id", required=True)
    p_vs.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    # Optional phase scope. The shell uses this to ask whether a durable *full*
    # visual pass exists before deciding to forward ``--resume``; it never
    # fabricates a run or creates a second lifecycle state.
    p_vs.add_argument("--phase", dest="phase", default=None)
    p_vs.add_argument(
        "--analysis-mode", dest="analysis_mode", default=None,
        choices=["v1", "v2_engineering"],
    )
    p_vs.set_defaults(func=cmd_visual_status)

    p_vrec = sub.add_parser(
        "visual-recover",
        help="Revert interrupted in-flight visual tasks to a recoverable state (no model call).",
    )
    p_vrec.add_argument("--data-dir", dest="data_dir", required=True)
    p_vrec.add_argument("--run-id", dest="run_id", required=True)
    p_vrec.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    # When the shell knows the run's recorded analysis mode, it asserts it here so a
    # V1 run can never be recovered through the V2 path (or vice versa).
    p_vrec.add_argument(
        "--analysis-mode", dest="analysis_mode", default=None,
        choices=["v1", "v2_engineering"],
    )
    # Distinguish an operator Stop from an unexpected process disappearance so
    # the recovered run is durably labelled truthfully (both remain resumable).
    p_vrec.add_argument(
        "--recover-reason", dest="recover_reason", default="interrupted",
        choices=["stopped", "interrupted"],
    )
    p_vrec.set_defaults(func=cmd_visual_recover)

    p_vctl = sub.add_parser(
        "visual-control",
        help="Set/clear the durable cooperative Pause request for a visual run (no model call).",
    )
    p_vctl.add_argument("--data-dir", dest="data_dir", required=True)
    p_vctl.add_argument("--run-id", dest="run_id", required=True)
    p_vctl.add_argument("--action", required=True, choices=["pause", "clear"])
    p_vctl.set_defaults(func=cmd_visual_control)

    p_act = sub.add_parser(
        "ai-connection-test",
        help="Bounded synthetic visual connection test (no project data).",
    )
    p_act.add_argument("--provider", default=None)
    p_act.add_argument("--model", default=None)
    p_act.add_argument("--timeout", dest="timeout_s", type=float, default=None)
    p_act.set_defaults(func=cmd_ai_connection_test)

    p_vr = sub.add_parser(
        "verify-root",
        help="Verify every registered file resolves under a candidate project root.",
    )
    p_vr.add_argument("--data-dir", dest="data_dir", required=True)
    p_vr.add_argument("--run-id", dest="run_id", required=True)
    p_vr.add_argument("--project-root", dest="project_root", required=True)
    p_vr.set_defaults(func=cmd_verify_root)

    p_v2run = sub.add_parser(
        "v2-dev-run",
        help="DEV-only: run the integrated V2 analysis (mock provider; requires BIM_V2_DEV=1).",
    )
    p_v2run.add_argument("--data-dir", dest="data_dir", required=True)
    p_v2run.add_argument("--run-id", dest="run_id", required=True)
    p_v2run.add_argument("--responses", default=None)
    p_v2run.add_argument("--rounds", type=int, default=1)
    p_v2run.add_argument("--max-workers", dest="max_workers", type=int, default=1)
    p_v2run.add_argument(
        "--worker-pilot", dest="worker_pilot", type=int, default=1,
        help="DEV-only bounded concurrent provider-dispatch worker count (1/2/4).",
    )
    p_v2run.add_argument(
        "--worker-stress", dest="worker_stress", action="store_true",
        help="Allow an explicit synthetic-only stress count above 4 (max 8).",
    )
    p_v2run.add_argument("--no-provider", dest="no_provider", action="store_true")
    p_v2run.add_argument("--no-render", dest="no_render", action="store_true")
    p_v2run.set_defaults(func=cmd_v2_dev_run)

    p_v2st = sub.add_parser(
        "v2-dev-status",
        help="DEV-only: durable V2 lifecycle status (requires BIM_V2_DEV=1).",
    )
    p_v2st.add_argument("--data-dir", dest="data_dir", required=True)
    p_v2st.add_argument("--run-id", dest="run_id", required=True)
    p_v2st.set_defaults(func=cmd_v2_dev_status)

    p_v2rec = sub.add_parser(
        "v2-dev-recover",
        help="DEV-only: recover in-flight V2 work after a crash (requires BIM_V2_DEV=1).",
    )
    p_v2rec.add_argument("--data-dir", dest="data_dir", required=True)
    p_v2rec.add_argument("--run-id", dest="run_id", required=True)
    p_v2rec.set_defaults(func=cmd_v2_dev_recover)

    p_v2ctl = sub.add_parser(
        "v2-dev-control",
        help="DEV-only: pause/stop/cancel/resume a V2 run (requires BIM_V2_DEV=1).",
    )
    p_v2ctl.add_argument("--data-dir", dest="data_dir", required=True)
    p_v2ctl.add_argument("--run-id", dest="run_id", required=True)
    p_v2ctl.add_argument(
        "--action", required=True,
        choices=["pause", "stop", "cancel", "resume", "release-uncertain"],
    )
    p_v2ctl.add_argument(
        "--reason", default=None,
        help="Required rationale for an explicit release of uncertain external requests.",
    )
    p_v2ctl.add_argument(
        "--request-fingerprint", dest="request_fingerprint", default=None,
        help=(
            "Exact uncertain provider request to release (required for "
            "--action release-uncertain)."
        ),
    )
    p_v2ctl.set_defaults(func=cmd_v2_dev_control)

    return parser


def main(argv: list[str] | None = None) -> int:
    # CONSTRUCTION REVIEW-29: the frozen bridge executable is also the private
    # OCR inference worker launcher. The sentinel is handled before argparse so
    # no normal bridge command can ever be mistaken for it. This is what makes
    # the hard per-inference timeout work in a packaged build without a second
    # interpreter or a bundled Python installation.
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] == "--ocr-inference-worker":
        _ensure_engine_on_path()
        from bim_engine.ocr_worker import main as ocr_worker_main

        return int(ocr_worker_main(raw_argv[1:]))
    parser = build_parser()
    args = parser.parse_args(raw_argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:  # pragma: no cover
        return _fail("stöðvað", 130)
    except DatabaseNotReadableError as exc:
        # A read could not be opened read-only; no write was attempted.
        return _fail(str(exc), 3, "database_not_readable")
    except Exception as exc:  # noqa: BLE001
        import traceback

        _REAL_STDOUT.write(
            json.dumps(
                {
                    "ok": False,
                    "bridge_version": BRIDGE_VERSION,
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(limit=4),
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        _REAL_STDOUT.flush()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
