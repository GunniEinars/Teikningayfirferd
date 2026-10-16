"""Explicit, durable **analysis-mode** selection (opt-in V2 engineering review).

The shipped product analyses a project through the V1 pipeline
(``extract | index | detect | visual``). The *integrated V2 engineering layer*
(``bim_engine.v2_dev_runtime``) is a different analysis of the same ingested run:
it consumes the same canonical evidence, but it performs a deterministic
specialist synthesis, a bounded, evidence-driven visual read, and a
source-grounded grid-span reconciliation (the ``GRID A-B`` correction).

This module owns the **one** production concept the integration needs: the
*selected analysis mode* for a run, and the pipeline versions that produced its
result. It is deliberately additive:

* the mode is persisted as an **append-only** ``run_events`` row
  (``analysis_mode_selected``); no table, no schema change (``SCHEMA_VERSION``
  stays 9);
* a run with no recorded mode is **V1** — every historical and every
  ordinary run keeps its exact previous behaviour;
* a run may **never silently change mode**: a resume or replay that requests a
  different mode than the one already recorded fails closed, so a V1 run cannot
  become a V2 job (and a V2 run cannot be downgraded) without an explicit,
  separate decision;
* the recorded provenance names the exact pipeline version set, so a reader can
  tell which engineering layer produced a run's findings.

Nothing here dispatches, renders or transmits. It is inert until an operator
explicitly selects the V2 mode *and* the DEV runtime is enabled
(``BIM_V2_DEV=1``) against an authorized synthetic root.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from .storage import Database

#: The mode-selection scheme version (the shape/meaning of the record below).
ANALYSIS_MODE_SCHEME_VERSION = "1.0.0"

#: The V1 (default) analysis: the shipped ``extract|index|detect|visual`` pipeline.
ANALYSIS_MODE_V1 = "v1"
#: The opt-in V2 engineering review (DEV-only, synthetic-only for now).
ANALYSIS_MODE_V2_ENGINEERING = "v2_engineering"

#: The exact set of supported modes. An unknown mode fails closed.
SUPPORTED_ANALYSIS_MODES: tuple[str, ...] = (
    ANALYSIS_MODE_V1,
    ANALYSIS_MODE_V2_ENGINEERING,
)

#: The append-only ``run_events`` kind carrying the selected mode.
ANALYSIS_MODE_EVENT_KIND = "analysis_mode_selected"

#: Accepted spellings for the V2 mode on the bridge/CLI surface. Deliberately
#: narrow: only an explicit operator selection resolves to the V2 mode.
_V2_ALIASES = frozenset({"v2", "v2_engineering", "v2-engineering", "v2engineering"})
#: Accepted spellings that resolve to the default V1 mode.
_V1_ALIASES = frozenset({"", "v1", "default", "heild", "grunn"})


class AnalysisModeError(RuntimeError):
    """Raised when a mode is unsupported or a run may not change mode."""


def normalize_analysis_mode(raw: Any) -> str:
    """Resolve a caller-supplied mode to a supported mode, or fail closed.

    Only an explicit V2 spelling selects the V2 mode; empty/absent/known V1
    spellings select V1; anything else raises.
    """
    value = str(raw or "").strip().lower()
    if value in _V2_ALIASES:
        return ANALYSIS_MODE_V2_ENGINEERING
    if value in _V1_ALIASES:
        return ANALYSIS_MODE_V1
    raise AnalysisModeError(f"unsupported analysis mode: {raw!r}")


def is_v2_mode(mode: str) -> bool:
    return mode == ANALYSIS_MODE_V2_ENGINEERING


def pipeline_versions() -> dict[str, str]:
    """The pipeline version set that identifies the *engineering layer* used.

    A reader of a run's ``analysis_mode_selected`` record can therefore see the
    exact orchestrator/planner/binding/adapter/provider/schema versions that
    produced its findings, without trusting a report document. The aggregation
    lives in the DEV runtime (the only module already permitted to consume the
    off-by-default V2 orchestrator/planner), so this mode module stays free of
    those imports; the result is prefixed with this scheme's own version.
    """
    from .v2_dev_runtime import v2_pipeline_versions

    versions = dict(v2_pipeline_versions())
    versions["analysis_mode_scheme_version"] = ANALYSIS_MODE_SCHEME_VERSION
    return versions


def record_analysis_mode(
    db: Database,
    run_id: str,
    mode: str,
    *,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Append the selected analysis mode (+ provenance) for ``run_id``.

    Append-only and idempotent by ``(mode)``: the same mode recorded twice adds a
    second, harmless, equivalent event; a *different* mode is refused by
    :func:`select_analysis_mode` before this is called.
    """
    resolved = normalize_analysis_mode(mode)
    payload: dict[str, Any] = {
        "mode": resolved,
        "scheme_version": ANALYSIS_MODE_SCHEME_VERSION,
        "pipeline_versions": pipeline_versions(),
    }
    if extra:
        payload.update({str(k): v for k, v in extra.items()})
    db.add_event(run_id, ANALYSIS_MODE_EVENT_KIND, json.dumps(payload, sort_keys=True))
    return payload


def recorded_analysis_mode(db: Database, run_id: str) -> dict[str, Any] | None:
    """The latest recorded analysis-mode record for ``run_id``, or ``None``.

    ``None`` means the run is V1: it has no recorded mode and is treated as the
    default. A malformed record is ignored (the run is then read as V1 here but a
    caller that requires a specific mode still fails closed on the missing match).
    """
    rows = db.conn.execute(
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC LIMIT 1",
        (run_id, ANALYSIS_MODE_EVENT_KIND),
    ).fetchall()
    if not rows:
        return None
    raw = rows[0]["detail"]
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def mode_from_record(record: Mapping[str, Any] | None) -> str:
    """The mode a recorded ``analysis_mode_selected`` payload binds a run to.

    A missing record is V1 (the default). A recorded but unrecognised mode is
    never silently treated as V1: ``normalize_analysis_mode`` raises.
    """
    if record is None:
        return ANALYSIS_MODE_V1
    return normalize_analysis_mode(record.get("mode"))


def recorded_provider_fixture(db: Database, run_id: str) -> dict[str, Any] | None:
    """The run's synthetic-fixture provenance, durable across a replay.

    A run's mode is immutable, but a later fixture-less V2 replay of the same run
    (which durably reuses the fixture-derived findings) would otherwise overwrite
    the newest event's ``provider_fixture`` with ``None`` while the synthetic
    findings remain. Once any recorded pass for the run used an offline fixture,
    that provenance must stay visible, so this returns the most recent recorded
    non-empty fixture record (read-only, newest first). Returns ``None`` when no
    pass used a fixture.
    """
    rows = db.conn.execute(
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC",
        (run_id, ANALYSIS_MODE_EVENT_KIND),
    ).fetchall()
    for row in rows:
        raw = row["detail"]
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        fixture = payload.get("provider_fixture")
        if isinstance(fixture, dict) and fixture:
            return fixture
    return None


def recorded_provider_authorization(db: Database, run_id: str) -> dict[str, Any] | None:
    """The run's live-authorization provenance, durable across a replay.

    A run's mode is immutable, but a later replay (which durably reuses the
    live-derived findings) would otherwise overwrite the newest event's
    ``provider_authorization`` with ``None`` while the live findings remain. Once
    any recorded pass for the run used a live authorization, that provenance must
    stay visible, so this returns the most recent recorded non-empty record
    (read-only, newest first). Returns ``None`` when no pass used a live provider.
    """
    rows = db.conn.execute(
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC",
        (run_id, ANALYSIS_MODE_EVENT_KIND),
    ).fetchall()
    for row in rows:
        raw = row["detail"]
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        authorization = payload.get("provider_authorization")
        if isinstance(authorization, dict) and authorization:
            return authorization
    return None


def effective_analysis_mode(db: Database, run_id: str) -> str:
    """The mode a run is bound to: the recorded mode, else V1 (the default)."""
    return mode_from_record(recorded_analysis_mode(db, run_id))


def select_analysis_mode(
    db: Database,
    run_id: str,
    requested: str,
    *,
    is_resume: bool,
) -> str:
    """Validate and, when appropriate, record a run's analysis mode (fail closed).

    Rules enforced here (before any V2 work happens):

    * an unsupported mode is refused;
    * a run that already has a recorded mode may only be continued with the
      *same* mode — a V1 run cannot silently become a V2 job, and a V2 run
      cannot be silently downgraded;
    * a **resume** may never select the V2 mode for a run that was created as V1
      (there is no recorded V2 provenance to continue from), so a historical run
      is never retroactively reprocessed as V2.

    A fresh (non-resume) V2 selection is recorded and returned. A V1 selection is
    returned without writing a record (V1 is the default; recording it would add
    noise to every ordinary run and is unnecessary).
    """
    resolved = normalize_analysis_mode(requested)
    existing = recorded_analysis_mode(db, run_id)
    # Derive the existing mode from the record already fetched (no second scan).
    existing_mode = mode_from_record(existing)

    if resolved == ANALYSIS_MODE_V2_ENGINEERING:
        if existing is not None and existing_mode != ANALYSIS_MODE_V2_ENGINEERING:
            raise AnalysisModeError(
                f"run {run_id!r} was analysed in mode {existing_mode!r}; it cannot "
                "silently change to the V2 engineering mode"
            )
        if existing is None:
            if is_resume:
                # There is no recorded V2 provenance to continue: a historical run
                # must never be retroactively reprocessed as V2 by a resume.
                raise AnalysisModeError(
                    "refusing to select the V2 engineering mode on a resume of a run "
                    "that was not created as a V2 run"
                )
            record_analysis_mode(db, run_id, resolved)
        return resolved

    # V1 selection.
    if existing is not None and existing_mode != ANALYSIS_MODE_V1:
        raise AnalysisModeError(
            f"run {run_id!r} was analysed in mode {existing_mode!r}; refusing to "
            "silently downgrade it to the default analysis"
        )
    return ANALYSIS_MODE_V1


__all__ = [
    "ANALYSIS_MODE_SCHEME_VERSION",
    "ANALYSIS_MODE_V1",
    "ANALYSIS_MODE_V2_ENGINEERING",
    "SUPPORTED_ANALYSIS_MODES",
    "ANALYSIS_MODE_EVENT_KIND",
    "AnalysisModeError",
    "normalize_analysis_mode",
    "is_v2_mode",
    "pipeline_versions",
    "record_analysis_mode",
    "recorded_analysis_mode",
    "recorded_provider_fixture",
    "recorded_provider_authorization",
    "mode_from_record",
    "effective_analysis_mode",
    "select_analysis_mode",
]
