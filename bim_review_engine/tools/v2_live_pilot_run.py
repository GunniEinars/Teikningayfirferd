"""Run the bounded, authorized first live DeepSeek synthetic pilot.

**This tool makes live external requests.** It is the single, explicit execution
entry point for the pilot and fails closed unless *every* gate holds:

* ``BIM_V2_DEV=1`` (the V2 development runtime);
* ``BIM_V2_SYNTHETIC_ROOTS`` authorizes the data directory (default-deny, never an
  installed/portable production root);
* ``BIM_V2_LIVE_PILOT=1`` with ``BIM_V2_LIVE_PILOT_ID``,
  ``BIM_V2_LIVE_PILOT_CONTENT`` (the exact content fingerprint) and
  ``BIM_V2_LIVE_PILOT_MAX_REQUESTS`` (a positive ceiling);
* optionally ``BIM_V2_LIVE_PILOT_LOCALIZED=1`` to authorize overview->localized
  escalation (the accepted Phase 9 localized ``region`` regime). Off by default:
  without it the pilot runs the shipped whole-page overview;
* the credential is present in the process environment as ``DEEPSEEK_API_KEY``
  (injected by the installed shell); it is never printed or stored.

Without all of these the run refuses and JSON with ``ok: false`` is emitted. The
request ceiling is enforced inside the provider boundary; an exhausted budget
leaves the remaining regions visible and unresolved.

The provider-free seam :func:`open_run` opens an already-prepared run (same DEV
gate and synthetic-root authorization) and builds the canonical snapshot **without
constructing a provider or making any request**; the offline preparation and
preflight tooling reuse it. Only :func:`run` reaches the provider path.

Usage (the exact form is recorded in the pilot manifest)::

    python tools/v2_live_pilot_run.py --data-dir <authorized-root> --run-id <id>
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_ENGINE = Path(__file__).resolve().parent.parent
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.config import Config  # noqa: E402
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import build_evidence_snapshot  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    V2DevError,
    authorize_synthetic_data_dir,
    require_dev,
)
from bim_engine.v2_diagnostic_capture import (  # noqa: E402
    V2DiagnosticError,
    diagnostic_capture_from_env,
)
from bim_engine.v2_live_pilot import (  # noqa: E402
    V2LivePilotError,
    authorize_live_pilot,
    build_deepseek_provider,
    run_live_pilot,
)


class MissingDatabaseError(V2LivePilotError):
    """The prepared run's database does not exist inside the authorized root."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        super().__init__(f"gagnagrunnur fannst ekki: {self.data_dir}")


@dataclass(frozen=True)
class OpenedRun:
    """An existing prepared run opened without any provider work.

    Builds the canonical collection and the immutable evidence snapshot from the
    prepared database only. No provider is constructed and no request is made, so
    this object is safe to build offline (preparation / preflight).
    """

    data_dir: Path
    config: Config
    db: Database
    run_id: str
    snapshot: Any

    def close(self) -> None:
        self.db.close()


def open_run(data_dir: str, run_id: str, *, env=None) -> OpenedRun:
    """Open an already-prepared run: DEV-gated and synthetic-root authorized.

    Resolves the authorized synthetic root, requires the prepared database and
    builds the canonical collection + evidence snapshot. It deliberately builds
    **no** provider and makes **no** external request: this is the sanctioned,
    provider-free open path reused by preparation and preflight.
    """
    require_dev(env)  # fails closed unless BIM_V2_DEV=1
    root = Path(authorize_synthetic_data_dir(data_dir, env))
    config = Config(data_dir=root)
    if not config.db_path.exists():
        raise MissingDatabaseError(root)
    db = Database(config.db_path)
    try:
        collection = build_collection_model(db, run_id)
        snapshot = build_evidence_snapshot(
            db, run_id, collection=collection,
            graph=build_cross_drawing_graph(db, run_id),
        )
    except BaseException:
        db.close()
        raise
    return OpenedRun(
        data_dir=root, config=config, db=db, run_id=run_id, snapshot=snapshot
    )


def run(data_dir: str, run_id: str, *, env=None) -> int:
    try:
        opened = open_run(data_dir, run_id, env=env)
    except MissingDatabaseError as exc:
        print(json.dumps({"ok": False, "error": "gagnagrunnur fannst ekki",
                          "data_dir": str(exc.data_dir)}))
        return 3
    db = opened.db
    try:
        authorization = authorize_live_pilot(opened.snapshot, env)
        session = build_deepseek_provider(authorization, env=env)
        # Diagnostic capture is off unless the operator explicitly points
        # BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR at a directory inside the authorized
        # synthetic root; it is credential-free and separate from canonical evidence.
        capture = diagnostic_capture_from_env(env)
        report = run_live_pilot(
            db, opened.config, run_id, authorization=authorization, session=session, env=env,
            diagnostic_capture=capture,
        )
        diagnostic_path = None
        if capture is not None:
            diagnostic_path = str(capture.save())
        print(json.dumps({
            "ok": True,
            "pilot_id": authorization.pilot_id,
            "content_fingerprint": authorization.content_fingerprint,
            "max_authorized_requests": authorization.max_requests,
            "localized_escalation": bool(authorization.localized_escalation),
            "diagnostic_capture": {
                "enabled": capture is not None,
                "record_count": capture.count if capture is not None else 0,
                "path": diagnostic_path,
            },
            "report": report.to_dict(),
        }, indent=2, default=str))
        return 0
    finally:
        db.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", dest="data_dir", required=True)
    parser.add_argument("--run-id", dest="run_id", required=True)
    args = parser.parse_args(argv)
    try:
        return run(args.data_dir, args.run_id)
    except (V2DevError, V2LivePilotError, V2DiagnosticError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
