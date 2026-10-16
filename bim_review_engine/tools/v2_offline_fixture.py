"""Write the DEV-only structured offline provider-response fixture (no provider call).

The V2 engineering analysis mode is reachable through the *normal* desktop workflow
(``start_analysis`` -> Rust job runner -> ``bim_bridge.py pipeline --step visual
--analysis-mode v2_engineering``). That route constructs no live provider, so a
synthetic GUI run can only produce an interpreted ``GRID A-B`` discrepancy if an
explicit DEV offline fixture supplies the model-like readings. This tool writes
that fixture: a versioned JSON document
(:mod:`bim_engine.v2_offline_fixture`) bound to a synthetic project's page ids and
source fingerprints.

It reuses the *accepted* synthetic GRID fixture's deterministic readings
(:mod:`tests._v2_binding_support`, itself built on
:mod:`tests._v2_realistic_fixture`): a weak whole-page overview read of the raster
``9700``, then a localized crop read that declares the inconsistent ``GRID 1 - B``
span so the engine's geometry-based reconstruction is exercised. The matching
``GRID B-C`` control is a separate fixture (:func:`write_control_fixture`).

It runs **entirely offline** and fails closed: ``BIM_V2_DEV=1`` and an explicitly
authorized synthetic root (``BIM_V2_SYNTHETIC_ROOTS``) are required, and the
output file must resolve inside that root. It constructs no provider, reads no
credential and makes no external request.

Usage::

    $env:BIM_V2_DEV = "1"
    $env:BIM_V2_SYNTHETIC_ROOTS = "<authorized-synthetic-root>"
    python -m tools.v2_offline_fixture --data-dir <root>\\project --out <root>\\responses.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ENGINE = Path(__file__).resolve().parent.parent
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    authorize_synthetic_data_dir,
    authorize_synthetic_path,
    require_dev,
)
from bim_engine.v2_offline_fixture import (  # noqa: E402
    V2_OFFLINE_FIXTURE_KIND,
    V2_OFFLINE_FIXTURE_VERSION,
    page_source_identities,
)

# The task kinds the two V2 passes actually issue for the synthetic GRID fixture
# (equal to the question origins): the whole-page overview and the localized
# escalation. They are distinct, so a single ``responses`` object can carry both.
OVERVIEW_TASK_KIND = "native_evidence_incomplete"
LOCALIZED_TASK_KIND = "low_trust_observation"


class _ResponseRequest:
    """The minimal request shape the deterministic fixture responder reads."""

    def __init__(self, origin: str) -> None:
        self.context = {"v2_origin": origin}
        self.images = [object()]


def _ab_responses() -> dict:
    """The two response bodies for the planted GRID A-B discrepancy (offline)."""
    from tests._v2_binding_support import fixture_ab_responder

    return {
        OVERVIEW_TASK_KIND: json.loads(
            fixture_ab_responder(_ResponseRequest(OVERVIEW_TASK_KIND))
        ),
        LOCALIZED_TASK_KIND: json.loads(
            fixture_ab_responder(_ResponseRequest(LOCALIZED_TASK_KIND))
        ),
    }


def _bc_responses() -> dict:
    """The two response bodies for the GRID B-C matching control (no finding)."""
    from tests._v2_binding_support import fixture_bc_responder

    return {
        OVERVIEW_TASK_KIND: json.loads(
            fixture_bc_responder(_ResponseRequest(OVERVIEW_TASK_KIND))
        ),
        LOCALIZED_TASK_KIND: json.loads(
            fixture_bc_responder(_ResponseRequest(LOCALIZED_TASK_KIND))
        ),
    }


def build_fixture(data_dir: Path, run_id: str, *, control: bool = False) -> dict:
    """Build the bound fixture document for the project at ``data_dir`` (read-only)."""
    db = Database.open_readonly(Path(data_dir) / "bim_review.sqlite3")
    try:
        page_uids, source_fingerprints = page_source_identities(db, run_id)
    finally:
        db.close()
    if not page_uids:
        raise SystemExit(f"no pages for run {run_id!r} in {data_dir}")
    return {
        "fixture_version": V2_OFFLINE_FIXTURE_VERSION,
        "kind": V2_OFFLINE_FIXTURE_KIND,
        "bindings": {
            "page_uids": sorted(page_uids),
            "source_fingerprints": dict(sorted(source_fingerprints.items())),
        },
        "responses": _bc_responses() if control else _ab_responses(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, help="The synthetic project dir.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out", required=True, help="Fixture output path (JSON).")
    parser.add_argument(
        "--control",
        action="store_true",
        help="Write the GRID B-C matching control instead of the A-B discrepancy.",
    )
    args = parser.parse_args(argv)

    require_dev()
    data_dir = authorize_synthetic_data_dir(args.data_dir)
    out_path = authorize_synthetic_path(args.out)
    document = build_fixture(data_dir, args.run_id, control=args.control)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
