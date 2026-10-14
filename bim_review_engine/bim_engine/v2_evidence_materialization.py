"""V2 Phase 8 — canonical visual-evidence materialization (off by default).

The second live DeepSeek synthetic pilot produced **admissible, source-bound model
observations** and committed them to the durable provider ledger, but they were
never routed into the canonical ``visual_observations`` evidence model. The scanned
sheet therefore stayed unresolved and engineering coverage stayed partial — an
*integration gap*, not a model or validation failure
(``V2_LIVE_PILOT_REPORT_2.md`` §6, ``V2_LIVE_PILOT_REMEDIATION_REPORT.md`` §E).

This module closes that gap with the **smallest correct adapter**: it takes the
already-validated, already-committed provider observations and persists them into
the *existing* canonical store (:class:`~bim_engine.visual_store.VisualStore`),
under the *existing* provenance/authority rules. It adds:

* **no second evidence model** — the rows are the shipped ``visual_observations``
  rows, read by the shipped :class:`~bim_engine.drawing_model.CollectionModel`;
* **no second provider path** — it consumes the outcomes of
  :func:`~bim_engine.v2_provider_integration.dispatch_provider_requests`;
* **no promotion** — a model observation is written with its validation status
  unchanged and is never marked ``verified_fact`` (the envelope projection
  classifies it as at most ``ai_supported_candidate``; a quarantined read becomes
  ``unsupported`` and can never satisfy a requirement).

Provenance retained on every materialized row (mission Part A §2):

* source drawing identity (``source_identifier``) and page identity (``page_uid``);
* the provider request fingerprint (``input_fingerprint``) — the durable lineage of
  the paid read that produced it;
* page/image/region provenance (``region_json``: region key, origin, render kind,
  render regime) plus the model's pixel coordinates (``image_x0``/``image_y0``) and
  the provider-normalized PDF coordinates (``pdf_x0``/``pdf_y0``);
* provider/model/prompt/schema versions, confidence/uncertainty, the reported
  ``text_seen``/``evidence_text`` and the validation classification.

Idempotency: materialization is a pure replay of a *committed* provider result.
``VisualStore.record_observation`` is ``INSERT OR IGNORE`` keyed on
``(visual_run_id, observation_fingerprint)``, and the visual run id is derived
deterministically from the run id, so re-running the same committed result inserts
nothing new and never duplicates canonical evidence.

This module is **off by default**: it is only reachable from the opt-in V2 DEV
runtime (``bim_engine.v2_dev_runtime``), which itself fails closed unless
``BIM_V2_DEV=1`` and an authorized synthetic data root is configured. No
production module imports it.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any, Mapping, Sequence

from .constants import SCHEMA_VERSION
from .drawing_model import _OBSERVATION_TRUSTED
from .index_store import stable_hash
from .v2_provider_integration import (
    OUTCOME_DISPATCHED,
    OUTCOME_REUSED_DURABLE,
)
from .visual_schema import ValidatedObservation
from .visual_store import VisualStore

V2_EVIDENCE_MATERIALIZATION_VERSION = "1.0.0"

#: Only a *committed* provider result is materialized. A truncated/malformed/
#: unusable response is retained in the durable attempt ledger but is not routed
#: into canonical evidence (it is not a resolved read); a genuinely late or
#: replayed result of an already-committed request is reused idempotently.
_MATERIALIZABLE_STATUSES = frozenset({OUTCOME_DISPATCHED, OUTCOME_REUSED_DURABLE})

_VALIDATED_FIELDS = frozenset(f.name for f in fields(ValidatedObservation))

#: The visual-run phase label for model-perception evidence routed by the DEV
#: runtime. Distinct from the shipped V1 phases so a report/reviewer can tell the
#: two producers apart without a second evidence model.
MATERIALIZED_PHASE = "v2_canonical_materialization"


@dataclass(frozen=True)
class MaterializationReport:
    """The honest, idempotent accounting of one materialization pass."""

    visual_run_id: str
    considered: int
    inserted: int
    deduplicated: int
    trusted: int
    quarantined: int

    @property
    def materialized(self) -> bool:
        """True when this pass inserted at least one *new* canonical observation."""
        return self.inserted > 0

    def to_dict(self) -> dict:
        return {
            "materialization_version": V2_EVIDENCE_MATERIALIZATION_VERSION,
            "visual_run_id": self.visual_run_id,
            "considered": self.considered,
            "inserted": self.inserted,
            "deduplicated": self.deduplicated,
            "trusted": self.trusted,
            "quarantined": self.quarantined,
            "materialized": self.materialized,
        }


def materialized_visual_run_id(run_id: str) -> str:
    """The deterministic canonical visual-run id for a run's materialized evidence.

    Deterministic (not time-based) so a replay targets the *same* visual run and
    ``INSERT OR IGNORE`` de-duplicates; a time-based id would create a new run on
    every pass and defeat idempotency.
    """
    return stable_hash(
        "v2-materialized-visual-run", V2_EVIDENCE_MATERIALIZATION_VERSION, run_id
    )


def existing_materialized_visual_run_id(db: Any, run_id: str) -> str | None:
    """The materialized visual-run id *if it already exists*, else ``None``.

    Used by the runtime to pin the canonical evidence explicitly (so a later,
    unrelated visual run can never shadow the materialized model evidence).
    """
    vrid = materialized_visual_run_id(run_id)
    row = db.conn.execute(
        "SELECT 1 FROM visual_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchone()
    return vrid if row is not None else None


def _as_validated_observation(raw: Any, page_uid: str) -> ValidatedObservation | None:
    """Reconstruct a :class:`ValidatedObservation` from a live object or durable dict.

    A committed durable result stores observations as plain dicts (via
    ``dataclasses.asdict``); a freshly dispatched result carries the live object.
    Both must materialize identically (idempotent replay), so the dict form is
    filtered to the dataclass fields and rebuilt. An unrecognisable payload is
    skipped, never guessed.
    """
    if isinstance(raw, ValidatedObservation):
        obs = raw
    elif isinstance(raw, Mapping):
        try:
            obs = ValidatedObservation(
                **{k: v for k, v in raw.items() if k in _VALIDATED_FIELDS}
            )
        except TypeError:  # pragma: no cover - defensive
            return None
    else:
        return None
    # The fingerprint is always (re)derived from the observation's own fields, so a
    # replayed dict can never carry a fingerprint that contradicts its content.
    obs.compute_fingerprint(page_uid)
    return obs


def _ensure_visual_run(
    store: VisualStore,
    vrid: str,
    run_id: str,
    *,
    provider: str | None,
    model: str | None,
    prompt_version: str,
    response_schema_version: str,
    is_live: bool,
) -> None:
    """Create the canonical visual run once (idempotent, fail-safe on a race)."""
    if store.get_visual_run(vrid) is not None:
        return
    try:
        store.create_visual_run(
            vrid, run_id, MATERIALIZED_PHASE, provider=provider, model=model,
            model_version=None, prompt_version=prompt_version,
            response_schema_version=response_schema_version,
            visual_rule_version=V2_EVIDENCE_MATERIALIZATION_VERSION,
            engine_version=V2_EVIDENCE_MATERIALIZATION_VERSION,
            schema_version=SCHEMA_VERSION, visual_config=None,
            manifest_fingerprint=None, index_digest=None, detection_id=None,
            authorized=True, is_live=bool(is_live), budget=None, status="completed",
            notes="V2 canonical materialization of validated model observations",
            skills_enabled=False,
        )
    except Exception:
        # A concurrent creator already inserted it: that is the desired state.
        if store.get_visual_run(vrid) is None:
            raise


def materialize_provider_outcomes(
    db: Any,
    run_id: str,
    *,
    outcomes: Sequence[Any],
    source_identifiers: Mapping[str, str] | None = None,
    is_live: bool = False,
) -> MaterializationReport:
    """Route validated, committed provider observations into canonical evidence.

    Every observation is written with its provenance and validation classification
    preserved. Trusted and quarantined reads are both persisted (so a quarantined
    read stays *visible* and distinguishable) but only a trusted read can later
    satisfy an engineering requirement (the envelope projection is the authority).
    """
    store = VisualStore(db)
    vrid = materialized_visual_run_id(run_id)
    source_identifiers = dict(source_identifiers or {})
    considered = inserted = deduplicated = trusted = quarantined = 0
    run_created = False
    for outcome in outcomes:
        status = str(getattr(outcome, "status", "") or "")
        if status not in _MATERIALIZABLE_STATUSES:
            continue
        task = getattr(outcome, "task", None)
        page_uid = str(getattr(task, "page_uid", "") or "")
        # A provider identity is mandatory: without it the canonical projection
        # would classify the row as deterministic evidence, so fail closed to no
        # write rather than risk mis-attributing a model read.
        task_provider = getattr(task, "provider", None)
        if not page_uid or not task_provider:
            continue
        observations = tuple(getattr(outcome, "observations", ()) or ())
        for raw in observations:
            obs = _as_validated_observation(raw, page_uid)
            if obs is None:
                continue
            considered += 1
            if not run_created:
                _ensure_visual_run(
                    store, vrid, run_id,
                    provider=task_provider,
                    model=getattr(task, "model", None),
                    prompt_version=str(getattr(task, "prompt_version", "") or ""),
                    response_schema_version=str(
                        getattr(task, "response_schema_version", "") or ""
                    ),
                    is_live=is_live,
                )
                run_created = True
            region = {
                "region_key": str(getattr(task, "region_key", "") or ""),
                "origin": str(getattr(task, "origin", "") or ""),
                "question_id": str(getattr(task, "question_id", "") or ""),
                "task_kind": getattr(task, "task_kind", None),
                "region_read_prompt_version": getattr(
                    task, "region_read_prompt_version", None
                ),
            }
            row_id = store.record_observation(
                vrid, run_id, task_id=None, render_id=None, page_uid=page_uid,
                source_identifier=source_identifiers.get(page_uid),
                obs=obs, provider=task_provider,
                model=getattr(task, "model", None),
                prompt_version=str(getattr(task, "prompt_version", "") or ""),
                response_schema_version=str(
                    getattr(task, "response_schema_version", "") or ""
                ),
                input_fingerprint=str(getattr(task, "request_fingerprint", "") or ""),
                region_json=region,
            )
            if row_id is None:
                deduplicated += 1
            else:
                inserted += 1
            status_v = str(getattr(obs, "validation_status", "") or "")
            if status_v in _OBSERVATION_TRUSTED:
                trusted += 1
            else:
                quarantined += 1
    return MaterializationReport(
        visual_run_id=vrid,
        considered=considered,
        inserted=inserted,
        deduplicated=deduplicated,
        trusted=trusted,
        quarantined=quarantined,
    )


__all__ = [
    "V2_EVIDENCE_MATERIALIZATION_VERSION",
    "MATERIALIZED_PHASE",
    "MaterializationReport",
    "materialized_visual_run_id",
    "existing_materialized_visual_run_id",
    "materialize_provider_outcomes",
]
