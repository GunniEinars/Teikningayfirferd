"""Prepare the persistent, offline synthetic Gate B project (no provider call).

Builds the *accepted* synthetic native/raster PDF pair
(:mod:`tests._v2_realistic_fixture`, ``native-a.pdf`` / ``scan-b.pdf``) through the
production extract -> index path and **preserves** the resulting SQLite project in
an explicit, authorized synthetic root, so the separately authorized live DeepSeek
requalification (Gate B) can open it with the existing pilot runner
(:mod:`tools.v2_live_pilot_run`).

This tool runs **entirely offline** and fails closed:

* ``BIM_V2_DEV=1`` and an explicitly authorized synthetic root
  (``BIM_V2_SYNTHETIC_ROOTS``) are required; installed/portable production roots
  are refused even if mistakenly listed (paths are resolved, so a junction or
  symlink into a protected location is rejected);
* a nonempty destination is refused unless it is the *same* validated preparation
  identity **and** ``--reuse`` is given (hashes re-verified), so an unrelated
  synthetic experiment is never overwritten;
* it constructs **no** provider, reads **no** credential and makes **no** external
  request;
* it generates no model observations and no findings, and never resumes any job.

Usage::

    $env:BIM_V2_DEV = "1"
    $env:BIM_V2_SYNTHETIC_ROOTS = "<authorized-synthetic-root>"
    python tools/v2_gateb_prepare.py --out <authorized-synthetic-root>\\gate-b [--reuse]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

_ENGINE = Path(__file__).resolve().parent.parent
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION  # noqa: E402
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.deepseek import (  # noqa: E402
    DEEPSEEK_BASE_URL,
    DEEPSEEK_CHAT_PATH,
    DEEPSEEK_FLASH_PRICING,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import build_evidence_snapshot  # noqa: E402
from bim_engine.orchestration import FOLLOWUP_NECESSITY_POLICY_VERSION  # noqa: E402
from bim_engine.skill_dimension import DIMENSION_ADAPTER_VERSION  # noqa: E402
from bim_engine.specialist_planning import SPECIALIST_PLANNER_VERSION  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    authorize_synthetic_data_dir,
    pilot_content_fingerprint,
    require_dev,
    source_snapshot_id,
)
from bim_engine.v2_element_binding import ELEMENT_BINDING_VERSION  # noqa: E402
from bim_engine.v2_live_pilot import (  # noqa: E402
    ENV_V2_LIVE_PILOT,
    ENV_V2_PILOT_CONTENT,
    ENV_V2_PILOT_ID,
    ENV_V2_PILOT_LOCALIZED,
    ENV_V2_PILOT_MAX_REQUESTS,
    V2LivePilotError,
)
from bim_engine.v2_localized_contract import LOCALIZED_CONTRACT_VERSION  # noqa: E402
from bim_engine.v2_localized_inspection import (  # noqa: E402
    DIMENSION_CONTEXT_PT,
    LOCALIZED_CROP_DPI,
    LOCALIZED_INSPECTION_VERSION,
)
from bim_engine.v2_pipeline_diagnostics import PIPELINE_DIAGNOSTICS_VERSION  # noqa: E402
from bim_engine.v2_provider_boundary import (  # noqa: E402
    V2_PROVIDER_BOUNDARY_VERSION,
    V2_REGION_READ_PROMPT_VERSION,
)
from bim_engine.v2_provider_integration import MAX_CONTENT_ATTEMPTS  # noqa: E402
from bim_engine.v2_response_schema import (  # noqa: E402
    V2_RESPONSE_SCHEMA_VERSION,
    schema_digest,
)
from tests._v2_binding_support import (  # noqa: E402
    AB_LABELS,
    AB_VALUE_PT,
    BC_LABELS,
    BC_VALUE_PT,
)
from tests._v2_realistic_fixture import (  # noqa: E402
    CONTROL_BAND,
    PLANTED_CONFLICT,
    UNRELATED_VALUES,
    project_realistic_conflict,
)
from tests.test_v2_relationship_reconciliation import (  # noqa: E402
    LIVE_MIS_DECLARATION,
)

PREPARATION_VERSION = "1.0.0"
PREPARATION_MANIFEST_NAME = "gate-b-preparation.json"
PROJECT_SUBDIR = "realistic_conflict"

#: The declared Gate B scope. The planner is expected to raise three content
#: identities: the whole-page overview read plus the two localized crops (the
#: GRID A-B discrepancy and the GRID B-C matching control). With
#: ``MAX_CONTENT_ATTEMPTS`` (2) attempts per identity the engine-consistent bound
#: is six *billable requests* — a CEILING, never a target. It is recorded here as a
#: *proposal*; the offline preflight independently confirms the count.
GATE_B_OVERVIEW_READS = 1
GATE_B_LOCALIZED_CROPS = 2
GATE_B_CONTENT_IDENTITIES = GATE_B_OVERVIEW_READS + GATE_B_LOCALIZED_CROPS
GATE_B_PER_CONTENT_ATTEMPT_LIMIT = MAX_CONTENT_ATTEMPTS
GATE_B_MAX_PROVIDER_CALLS = GATE_B_CONTENT_IDENTITIES * GATE_B_PER_CONTENT_ATTEMPT_LIMIT

#: Conservative per-request bounds used only for the cost *estimate* (peak rate,
#: all cache-miss). The engine has no separate cost counter; the enforced limit is
#: the request-count ceiling.
GATE_B_MAX_OUTPUT_TOKENS_PER_REQUEST = 4096
GATE_B_MAX_INPUT_TOKENS_PER_REQUEST_BOUND = 6000

_EXPECTED_FILES = ("native-a.pdf", "scan-b.pdf")
_REQUIRED_TABLES = (
    "runs", "run_files", "run_pages", "text_spans", "visual_observations",
    "relationship_nodes", "relationship_edges",
)

#: A fixed instant inside a documented peak window (Monday 02:00 UTC), so the cost
#: estimate is the *peak* worst case regardless of when the tool is run.
_PEAK_INSTANT = datetime(2026, 1, 5, 2, 0, tzinfo=timezone.utc)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _source_hashes(root: Path) -> dict[str, str]:
    src = Path(root) / PROJECT_SUBDIR / "src"
    return {p.name: _sha256_file(p) for p in sorted(src.glob("*.pdf"))}


def _per_file_fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps(files, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _snapshot_for(db: Database, run_id: str):
    collection = build_collection_model(db, run_id)
    return build_evidence_snapshot(
        db, run_id, collection=collection,
        graph=build_cross_drawing_graph(db, run_id),
    )


def _verify_project(project, source_hashes: dict[str, str]) -> dict:
    """Verify the prepared schema and the registered source files (fail closed)."""
    db = project.db
    tables = {
        r["name"]
        for r in db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    missing = sorted(set(_REQUIRED_TABLES) - tables)
    registered = {
        r["rel_path"]: r["sha256"]
        for r in db.conn.execute(
            "SELECT rel_path, sha256 FROM run_files WHERE run_id = ? "
            "ORDER BY rel_path",
            (project.run_id,),
        ).fetchall()
    }
    pages = db.conn.execute(
        "SELECT COUNT(*) c FROM run_pages WHERE run_id = ?", (project.run_id,)
    ).fetchone()["c"]
    run = db.conn.execute(
        "SELECT status, created_at FROM runs WHERE run_id = ?", (project.run_id,)
    ).fetchone()
    files_ok = (
        set(registered) == set(_EXPECTED_FILES)
        and set(source_hashes) == set(_EXPECTED_FILES)
        and all(registered.get(k) == source_hashes.get(k) for k in _EXPECTED_FILES)
    )
    if missing:
        raise V2DevError(
            "the prepared database is missing required tables: " + ", ".join(missing)
        )
    if not files_ok:
        raise V2DevError(
            "the prepared source files do not match the registered run files; "
            f"registered={registered!r} source={source_hashes!r}"
        )
    if pages != len(_EXPECTED_FILES):
        raise V2DevError(
            f"expected {len(_EXPECTED_FILES)} prepared pages, found {pages}"
        )
    return {
        "schema_ok": True,
        "missing_tables": missing,
        "required_tables": list(_REQUIRED_TABLES),
        "source_files": source_hashes,
        "registered_files": registered,
        "hashes_match": files_ok,
        "pages": pages,
        "run_status": run["status"] if run else None,
        "run_created_at": run["created_at"] if run else None,
    }


def _runner_compat(
    data_dir: Path, run_id: str, env, expected_fingerprint: str
) -> dict:
    """Confirm the real pilot runner can open the prepared project (no dispatch).

    Reuses the runner's own provider-free :func:`tools.v2_live_pilot_run.open_run`;
    no provider is built and no credential is read.
    """
    from tools.v2_live_pilot_run import open_run

    compat_env = dict(os.environ if env is None else env)
    compat_env[ENV_V2_DEV] = "1"
    opened = open_run(str(data_dir), run_id, env=compat_env)
    try:
        fingerprint = pilot_content_fingerprint(opened.snapshot)
    finally:
        opened.close()
    matches = fingerprint == expected_fingerprint
    if not matches:
        raise V2DevError(
            "the pilot runner computed a different content fingerprint for the "
            "prepared project; refusing to record an inconsistent preparation"
        )
    return {
        "runner_open_ok": True,
        "runner_content_fingerprint": fingerprint,
        "runner_content_fingerprint_match": matches,
    }


def _cost_estimate(max_calls: int) -> dict:
    per_call, _ = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_miss=GATE_B_MAX_INPUT_TOKENS_PER_REQUEST_BOUND,
        output=GATE_B_MAX_OUTPUT_TOKENS_PER_REQUEST,
        when=_PEAK_INSTANT,
    )
    return {
        "assumed_input_token_bound": GATE_B_MAX_INPUT_TOKENS_PER_REQUEST_BOUND,
        "assumed_max_output_tokens": GATE_B_MAX_OUTPUT_TOKENS_PER_REQUEST,
        "peak_rate_per_call_usd": per_call,
        "peak_rate_ceiling_usd": round(per_call * max(1, int(max_calls)), 6),
        "note": (
            "Upper-bound estimate at peak rate with every input token counted as a "
            "cache miss; the API's reported usage is authoritative. The estimate is "
            "not separately enforced: the enforced limit is the request-count ceiling."
        ),
    }


def _build_manifest(root: Path, project, env) -> dict:
    files = _source_hashes(root)
    verification = _verify_project(project, files)
    snapshot = _snapshot_for(project.db, project.run_id)
    content_fingerprint = pilot_content_fingerprint(snapshot)
    snapshot_id = source_snapshot_id(snapshot)
    data_dir = Path(project.config.data_dir)
    db_path = Path(project.db.db_path)
    compat = _runner_compat(data_dir, project.run_id, env, content_fingerprint)
    cost = _cost_estimate(GATE_B_MAX_PROVIDER_CALLS)
    per_file = _per_file_fingerprint(files)
    return {
        "preparation_version": PREPARATION_VERSION,
        "created": datetime.now(timezone.utc).isoformat(),
        "gate": "B",
        "kind": "synthetic_offline_preparation",
        "status": "PREPARED_OFFLINE",
        "authorization": (
            "NONE — no provider dispatch is authorized; a separate, explicit, "
            "content-bound operator consent is required before any live request"
        ),
        "dispatch_enabled": False,
        "provider_calls_made": 0,
        "credential_read": False,
        "offline": True,
        "project": {
            "name": PROJECT_SUBDIR,
            "run_id": project.run_id,
            "data_dir": str(data_dir),
            "db_path": str(db_path),
            "source_root": str(project.config.source_root),
        },
        "reproducible_inputs": {
            "fixture": "tests._v2_realistic_fixture.project_realistic_conflict",
            "native_sheet": "native-a.pdf (ab=9400, bc=5000, cd=3000, detail=2600)",
            "raster_sheet": (
                "scan-b.pdf = scanned_from(native geometry with ab=9700, bc=5000, "
                "cd=3000, detail=2600); no text layer"
            ),
            "deterministic": True,
            "pipeline": (
                "production extract -> index (ProcessingController + "
                "IndexingController); no V2 analysis, no provider request"
            ),
        },
        "sources": {**files, "per_file_fingerprint": per_file},
        "content_identity": {
            "content_fingerprint": content_fingerprint,
            "source_snapshot_id": snapshot_id,
            "files": len(files),
            "pages": verification["pages"],
        },
        "planned_transmission": {
            "files": list(files),
            "pages": verification["pages"],
            "overview_reads": GATE_B_OVERVIEW_READS,
            "localized_crops": GATE_B_LOCALIZED_CROPS,
            "content_identities": GATE_B_CONTENT_IDENTITIES,
            "note": (
                "the two pages are the only files/pages eligible; a localized crop "
                "is a 300 dpi sub-region of a page, not a new page; the three "
                "content identities are the whole-page overview read and the two "
                "localized crops (GRID A-B discrepancy + GRID B-C matching control)"
            ),
        },
        "planned_acquisition": {
            "ab_value_pt": list(AB_VALUE_PT),
            "bc_value_pt": list(BC_VALUE_PT),
            "ab_labels": [[t, list(xy)] for t, xy in AB_LABELS],
            "bc_labels": [[t, list(xy)] for t, xy in BC_LABELS],
            "dimension_context_pt": DIMENSION_CONTEXT_PT,
            "localized_crop_dpi": LOCALIZED_CROP_DPI,
            "native_page_uid": project.native_page_uid,
            "raster_page_uid": project.raster_page_uid,
            "note": (
                "fixture source coordinates and page identities only; these are "
                "operator-facing and never placed in the provider prompt"
            ),
        },
        "planted_ground_truth": {
            "conflict": dict(PLANTED_CONFLICT),
            "control_band": dict(CONTROL_BAND),
            "unrelated_values": {k: list(v) for k, v in UNRELATED_VALUES.items()},
            "live_mis_declaration": LIVE_MIS_DECLARATION,
            "note": "defined here for scoring only; never transmitted to the provider",
        },
        "provider": {
            "name": "deepseek",
            "endpoint": f"{DEEPSEEK_BASE_URL}{DEEPSEEK_CHAT_PATH}",
            "model_id": DEEPSEEK_MODEL_ID,
            "model_version": DEEPSEEK_MODEL_VERSION,
            "provider_kind": "deepseek",
            "max_retries": 0,
            "thinking": False,
            "live_calls": 0,
        },
        "rendering": {
            "overview_dpi": 120,
            "localized_crop_dpi": LOCALIZED_CROP_DPI,
            "dimension_context_pt": DIMENSION_CONTEXT_PT,
            "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
            "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
        },
        "versions": {
            "v2_provider_boundary": V2_PROVIDER_BOUNDARY_VERSION,
            "prompt_version": PROMPT_VERSION,
            "response_schema_version": VISUAL_SCHEMA_VERSION,
            "v2_response_schema_version": V2_RESPONSE_SCHEMA_VERSION,
            "v2_response_schema_digest": schema_digest(),
            "region_read_prompt_version": V2_REGION_READ_PROMPT_VERSION,
            "localized_contract_version": LOCALIZED_CONTRACT_VERSION,
            "localized_inspection_version": LOCALIZED_INSPECTION_VERSION,
            "dimension_adapter_version": DIMENSION_ADAPTER_VERSION,
            "element_binding_version": ELEMENT_BINDING_VERSION,
            "pipeline_diagnostics_version": PIPELINE_DIAGNOSTICS_VERSION,
            "specialist_planner_version": SPECIALIST_PLANNER_VERSION,
            "followup_necessity_policy_version": FOLLOWUP_NECESSITY_POLICY_VERSION,
        },
        "proposed_budget": {
            "content_identities": GATE_B_CONTENT_IDENTITIES,
            "overview_reads": GATE_B_OVERVIEW_READS,
            "localized_crops": GATE_B_LOCALIZED_CROPS,
            "per_content_attempt_limit": GATE_B_PER_CONTENT_ATTEMPT_LIMIT,
            "max_provider_calls": GATE_B_MAX_PROVIDER_CALLS,
            "max_provider_calls_is_a_ceiling_not_a_target": True,
            "no_transmission_outside_the_two_bound_files": True,
            "no_automatic_budget_expansion": True,
            "identity_count_note": (
                "the three content identities are the engine's plan for a "
                "deterministic overview read (1 whole-page overview + 2 localized "
                "crops); only sub-regions of the two bound pages can ever be "
                f"rendered, and the {GATE_B_MAX_PROVIDER_CALLS}-request ceiling is "
                "enforced before dispatch regardless of how many low-trust values "
                "the live model reports"
            ),
            "ceiling_basis": (
                f"{GATE_B_CONTENT_IDENTITIES} content identities x "
                f"MAX_CONTENT_ATTEMPTS ({GATE_B_PER_CONTENT_ATTEMPT_LIMIT}) = "
                f"{GATE_B_MAX_PROVIDER_CALLS}; the engine's own bounded worst case "
                "for the declared scope, not an arbitrary allowance"
            ),
            "enforced_limit": "request-count ceiling, enforced before dispatch",
            "spending_estimate": cost,
        },
        "accounting": {
            "proposed_max_calls": GATE_B_MAX_PROVIDER_CALLS,
            "actually_dispatched_calls": 0,
            "reused_results": 0,
            "failed_attempts": 0,
            "total_tokens_used": 0,
            "estimated_cost_usd": cost["peak_rate_ceiling_usd"],
            "enforced_limits": [
                f"request-count ceiling {GATE_B_MAX_PROVIDER_CALLS}",
                f"{GATE_B_PER_CONTENT_ATTEMPT_LIMIT} attempts per content identity",
            ],
        },
        "verification": {**verification, **compat},
        "execution_command": {
            "note": (
                "NOT executed by this preparation. Provided for the separately "
                "authorized operator. DEEPSEEK_API_KEY is injected by the installed "
                "shell and is never set or printed here."
            ),
            "env": {
                ENV_V2_DEV: "1",
                ENV_V2_SYNTHETIC_ROOTS: str(root),
                ENV_V2_LIVE_PILOT: "1",
                ENV_V2_PILOT_ID: "gateb-<pilot-id>",
                ENV_V2_PILOT_CONTENT: content_fingerprint,
                ENV_V2_PILOT_MAX_REQUESTS: str(GATE_B_MAX_PROVIDER_CALLS),
                ENV_V2_PILOT_LOCALIZED: "1 (pass 2 only)",
            },
            "pass_1_overview": (
                f"python tools/v2_live_pilot_run.py --data-dir {data_dir} "
                f"--run-id {project.run_id}"
            ),
            "pass_2_localized": (
                f"python tools/v2_live_pilot_run.py --data-dir {data_dir} "
                f"--run-id {project.run_id}"
            ),
        },
        "limitations": [
            "no held-out geometry/layout variant exists; the prepared content "
            "reuses the accepted fixture coordinates (realistic_dimension_pdf "
            "hard-codes AXIS_LETTERS/AXIS_DIGITS and the value coordinates)",
            "Gate B proves fresh provider compatibility with the corrected pipeline; "
            "it does not establish generalization to arbitrary real drawings",
            "the GRID A-B vs GRID B-C discrepancy is surfaced as an AI-supported "
            "(interpreted) candidate, never a verified fact",
        ],
    }


def _load_existing_manifest(root: Path) -> dict | None:
    path = root / PREPARATION_MANIFEST_NAME
    if not path.exists():
        return None
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return manifest if isinstance(manifest, dict) else None


def _verify_existing(root: Path, manifest: dict, env) -> dict | None:
    """Reuse an existing preparation only when its identity is hash-verified.

    The manifest-supplied database path is **re-authorized** (it must resolve
    inside this authorized root and outside every protected production root) and is
    opened strictly **read-only** (``Database.open_readonly``), so a crafted or
    stale manifest can never make the tool write outside the authorized root, and
    the reused database is left byte-for-byte unchanged.
    """
    if manifest.get("preparation_version") != PREPARATION_VERSION:
        return None
    recorded_sources = {
        k: v for k, v in (manifest.get("sources") or {}).items()
        if k != "per_file_fingerprint"
    }
    try:
        current_sources = _source_hashes(root)
    except OSError:
        return None
    if recorded_sources != current_sources:
        return None
    if _per_file_fingerprint(current_sources) != (
        manifest.get("sources") or {}
    ).get("per_file_fingerprint"):
        return None

    project = manifest.get("project") or {}
    run_id = str(project.get("run_id") or "")
    try:
        resolved_db = Path(str(project.get("db_path") or "")).resolve()
    except OSError:
        return None
    if not run_id or not resolved_db.is_file():
        return None
    # The database path comes from the manifest: re-authorize it deterministically.
    try:
        if not resolved_db.is_relative_to(root.resolve()):
            return None
        authorize_synthetic_data_dir(resolved_db.parent, env)
    except (V2DevError, OSError):
        return None
    recorded_db_sha = str(project.get("db_sha256") or "")
    if recorded_db_sha and _sha256_file(resolved_db) != recorded_db_sha:
        return None

    try:
        db = Database.open_readonly(resolved_db)
    except sqlite3.OperationalError:
        return None
    try:
        row = db.conn.execute(
            "SELECT 1 FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        registered = {
            r["rel_path"]: r["sha256"]
            for r in db.conn.execute(
                "SELECT rel_path, sha256 FROM run_files WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        }
        if registered != current_sources:
            return None
        pages = db.conn.execute(
            "SELECT COUNT(*) c FROM run_pages WHERE run_id = ?", (run_id,)
        ).fetchone()["c"]
        if pages != len(_EXPECTED_FILES):
            return None
        fingerprint = pilot_content_fingerprint(_snapshot_for(db, run_id))
    except (sqlite3.Error, OSError, ValueError):
        return None
    finally:
        db.close()
    if fingerprint != (manifest.get("content_identity") or {}).get(
        "content_fingerprint"
    ):
        return None
    reused = dict(manifest)
    reused["reused"] = True
    return reused


def build_preparation(out_dir, *, env=None, reuse: bool = False) -> dict:
    """Prepare (or reuse) the persistent synthetic Gate B project. Offline."""
    require_dev(env)
    root = Path(authorize_synthetic_data_dir(out_dir, env))

    if root.exists() and not root.is_dir():
        raise V2DevError(
            f"destination {str(root)!r} exists and is not a directory; refusing"
        )
    if root.is_dir() and any(root.iterdir()):
        if not reuse:
            raise V2DevError(
                f"destination {str(root)!r} is not empty; refusing to overwrite it "
                "(pass --reuse to reuse an identical, hash-verified preparation)"
            )
        existing = _load_existing_manifest(root)
        verified = _verify_existing(root, existing, env) if existing else None
        if verified is None:
            raise V2DevError(
                f"destination {str(root)!r} is not empty and does not hold a "
                "validated Gate B preparation of this exact identity; refusing to "
                "overwrite an unrelated experiment"
            )
        return verified

    root.mkdir(parents=True, exist_ok=True)
    project = project_realistic_conflict(root)
    try:
        manifest = _build_manifest(root, project, env)
    finally:
        project.db.close()
    # The database bytes must be hashed *after* the connection is closed (SQLite
    # checkpoints on close), so the recorded digest matches the persisted file.
    manifest["project"]["db_sha256"] = _sha256_file(
        Path(manifest["project"]["db_path"])
    )
    _write_manifest(root, manifest)
    return manifest


def _write_manifest(root: Path, manifest: dict) -> Path:
    path = Path(root) / PREPARATION_MANIFEST_NAME
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", dest="out", required=True,
                        help="authorized synthetic root for the prepared project")
    parser.add_argument("--reuse", action="store_true",
                        help="reuse an identical, hash-verified existing preparation")
    args = parser.parse_args(argv)
    try:
        manifest = build_preparation(args.out, reuse=args.reuse)
    except (V2DevError, V2LivePilotError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    print(json.dumps({
        "ok": True,
        "reused": bool(manifest.get("reused")),
        "prepared_project": manifest["project"]["name"],
        "run_id": manifest["project"]["run_id"],
        "data_dir": manifest["project"]["data_dir"],
        "db_path": manifest["project"]["db_path"],
        "content_fingerprint": manifest["content_identity"]["content_fingerprint"],
        "max_provider_calls_ceiling": manifest["proposed_budget"]["max_provider_calls"],
        "provider_calls_made": manifest["provider_calls_made"],
        "manifest": str(Path(args.out) / PREPARATION_MANIFEST_NAME),
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
