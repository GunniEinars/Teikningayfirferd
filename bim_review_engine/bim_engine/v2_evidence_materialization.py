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
* page/image/region provenance (``region_json``: region key, origin, the provider
  task kind) plus the model's pixel coordinates (``image_x0``/``image_y0``) and the
  provider-normalized PDF coordinates (``pdf_x0``/``pdf_y0``);
* provider/model/prompt/schema versions, confidence/uncertainty, the reported
  ``text_seen``/``evidence_text`` and the validation classification.

Idempotency: materialization is a pure replay of a *committed* provider result.
The canonical observation identity is the **versioned evidence identity** of
:mod:`bim_engine.v2_evidence_identity` — ``H(claim, acquisition)`` — where the
claim is the observed text/target/value and the acquisition is the source-content
fingerprint, the source region/crop, the rendered-image identity, the task kind and
the provider/prompt/schema/validator versions. ``VisualStore.record_observation`` is
``INSERT OR IGNORE`` keyed on ``(visual_run_id, observation_fingerprint)`` and the
visual run id is derived deterministically from the run id, so re-running the same
acquisition inserts nothing new and never duplicates canonical evidence. The
validation classification is deliberately *not* part of the identity, so a mere
status-string change cannot manufacture an independent observation; whereas a
genuinely different acquisition (e.g. a localized crop re-reading a token that an
earlier whole-page overview could only quarantine) coexists instead of being
silently discarded (Phase 9, finding A1).

This module is **off by default**: it is only reachable from the opt-in V2 DEV
runtime (``bim_engine.v2_dev_runtime``), which itself fails closed unless
``BIM_V2_DEV=1`` and an authorized synthetic data root is configured. No
production module imports it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from typing import Any, Mapping, Sequence

from .constants import SCHEMA_VERSION
from .drawing_model import _OBSERVATION_TRUSTED
from .index_store import stable_hash
from .v2_localized_inspection import LOCALIZED_RENDER_KIND as _LOCALIZED_RENDER_KIND
from .v2_evidence_identity import (
    V2_EVIDENCE_IDENTITY_VERSION,
    AcquisitionIdentity,
    ObservationRecord,
    acquisition_from,
    authority_rank,
    claim_key,
    evidence_fingerprint,
    reconcile,
    subject_key,
)
from .v2_provider_integration import (
    OUTCOME_DISPATCHED,
    OUTCOME_REUSED_DURABLE,
)
from .visual_schema import ValidatedObservation
from .visual_store import VisualStore

#: The *visual-run* (id) derivation version. Deliberately frozen: it determines
#: the durable canonical visual-run id, so bumping it would create a new visual
#: run on every replay and defeat ``INSERT OR IGNORE`` idempotency for existing
#: persisted synthetic evidence. The observation *identity* scheme is versioned
#: separately (:data:`~bim_engine.v2_evidence_identity.V2_EVIDENCE_IDENTITY_VERSION`),
#: so a scheme upgrade adds acquisition rows without orphaning the existing run.
V2_EVIDENCE_MATERIALIZATION_VERSION = "1.0.0"

#: Only a *committed* provider result is materialized. A truncated/malformed/
#: unusable response is retained in the durable attempt ledger but is not routed
#: into canonical evidence (it is not a resolved read); a genuinely late or
#: replayed result of an already-committed request is reused idempotently.
_MATERIALIZABLE_STATUSES = frozenset({OUTCOME_DISPATCHED, OUTCOME_REUSED_DURABLE})

_VALIDATED_FIELDS = frozenset(f.name for f in fields(ValidatedObservation))


def _normalize_observation_for_persistence(obs: Any) -> None:
    """Derive only the comparison identity that is reliably implied.

    The model's own ``comparison_type`` wins. When it is absent, the canonical
    observation kind decides the *family* (a dimension is a numeric measurement;
    a tagged elevation marker is an elevation level). A normalized value is only
    written when the printed value and unit parse cleanly and the declared unit
    agrees; nothing is guessed, and the observation's validation status is never
    raised by this normalization.
    """
    from .constants import (
        COMPARISON_TYPE_ELEVATION,
        COMPARISON_TYPE_NUMERIC,
        OBS_DIMENSION,
        OBS_ELEVATION_MARKER,
    )

    if obs.comparison_type is None:
        if obs.observation_type == OBS_DIMENSION and obs.element_identifier:
            obs.comparison_type = COMPARISON_TYPE_NUMERIC
        elif obs.observation_type == OBS_ELEVATION_MARKER and obs.element_identifier:
            obs.comparison_type = COMPARISON_TYPE_ELEVATION
    if obs.normalized_value is None and obs.observation_type == OBS_DIMENSION:
        from .visual_comparison import parse_quantity, to_base_value

        quantity = parse_quantity(obs.text_seen)
        if (
            quantity is not None
            and quantity.unit
            and obs.unit
            and quantity.unit == obs.unit
        ):
            base = to_base_value(quantity)
            if base is not None:
                obs.normalized_value = round(float(base), 6)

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
    #: Observations refused because their acquisition was incomplete or their
    #: source content fingerprint did not match the page (fail closed, no write).
    refused: int = 0
    #: Claims whose strongest acquisition is a *different*, strictly stronger
    #: acquisition than an earlier one (a real evidence upgrade).
    upgraded: int = 0
    #: Distinct acquisitions of a claim that were retained but superseded.
    superseded: int = 0
    #: Subjects observed with mutually different values (preserved, never resolved).
    conflicts: int = 0

    @property
    def materialized(self) -> bool:
        """True when this pass inserted at least one *new* canonical observation."""
        return self.inserted > 0

    def to_dict(self) -> dict:
        return {
            "materialization_version": V2_EVIDENCE_MATERIALIZATION_VERSION,
            "evidence_identity_version": V2_EVIDENCE_IDENTITY_VERSION,
            "visual_run_id": self.visual_run_id,
            "considered": self.considered,
            "inserted": self.inserted,
            "deduplicated": self.deduplicated,
            "trusted": self.trusted,
            "quarantined": self.quarantined,
            "refused": self.refused,
            "upgraded": self.upgraded,
            "superseded": self.superseded,
            "conflicts": self.conflicts,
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


def _page_source_sha(db: Any, page_uid: str) -> str:
    """The canonical source-content sha256 of a page, from the shipped pages row.

    Used to bind an acquisition to the exact source bytes it was read from when the
    caller does not supply the pinned snapshot fingerprint, and to detect a
    supplied/stored *mismatch* (which fails closed).
    """
    row = db.conn.execute(
        "SELECT sha256 FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if row is None:
        return ""
    try:
        return str(row["sha256"] or "")
    except Exception:  # pragma: no cover - sqlite Row or tuple
        return str(row[0] or "")


def _within_localized_crop(obs: Any, acquisition: AcquisitionIdentity) -> bool:
    """True when a reading's source coordinate lies inside the crop that was sent.

    A localized reading that maps *outside* the requested source region is not
    localized evidence of that region, so it is refused rather than trusted.
    """
    x = getattr(obs, "pdf_x", None)
    y = getattr(obs, "pdf_y", None)
    if x is None or y is None:
        return False
    x0, y0, x1, y1 = (
        acquisition.crop_x0, acquisition.crop_y0,
        acquisition.crop_x1, acquisition.crop_y1,
    )
    if None in (x0, y0, x1, y1):
        return False
    tol = 1.0
    return (x0 - tol) <= float(x) <= (x1 + tol) and (y0 - tol) <= float(y) <= (y1 + tol)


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
    existing = store.get_visual_run(vrid)
    if existing is not None:
        # Never claim completion for a run that is still mid-materialization. A
        # historical completed row without a timestamp may be stamped; a running
        # row is left running until the caller finishes writing its observations.
        if (
            str(existing["status"] or "") == "completed"
            and not existing["completed_at"]
        ):
            store.set_visual_run_status(vrid, "completed", completed=True)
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
            authorized=True, is_live=bool(is_live), budget=None, status="running",
            notes="V2 canonical materialization of validated model observations",
            skills_enabled=False,
        )
    except Exception:
        # A concurrent creator already inserted it: that is the desired state.
        if store.get_visual_run(vrid) is None:
            raise
        return
    # Completion is stamped only after every observation row (and the
    # reconciliation) has been written; see materialize_provider_outcomes.


def _observation_records(store: VisualStore, vrid: str) -> list[ObservationRecord]:
    """Rebuild the reconciliation projection from the *stored* canonical rows.

    Claim/subject/authority are recomputed from the persisted row fields (never
    from an in-memory object), so reconciliation is a deterministic function of
    durable state and is identical across a restart.
    """
    records: list[ObservationRecord] = []
    for row in store.list_observations(vrid):
        try:
            comparison = json.loads(row["comparison_json"]) if row["comparison_json"] else {}
        except Exception:  # pragma: no cover - defensive
            comparison = {}
        structured = (comparison or {}).get("structured") or {}
        try:
            normalized = (
                json.loads(row["normalized_value_json"])
                if row["normalized_value_json"] else None
            )
        except Exception:  # pragma: no cover - defensive
            normalized = None
        page_uid = str(row["page_uid"] or "")
        records.append(
            ObservationRecord(
                fingerprint=str(row["observation_fingerprint"] or ""),
                claim_key=claim_key(
                    page_uid,
                    observation_type=str(row["observation_type"] or ""),
                    text_seen=row["text_seen"],
                    target_identifier=row["target_identifier"],
                    normalized_value=normalized,
                    pdf_x=row["pdf_x0"],
                    pdf_y=row["pdf_y0"],
                ),
                subject_key=subject_key(
                    page_uid,
                    observation_type=str(row["observation_type"] or ""),
                    pdf_x=row["pdf_x0"],
                    pdf_y=row["pdf_y0"],
                    element_identifier=row["element_identifier"],
                ),
                authority=authority_rank(
                    str(row["validation_status"] or ""),
                    structured.get("evidence_level"),
                ),
                validation_status=str(row["validation_status"] or ""),
            )
        )
    return records


def materialize_provider_outcomes(
    db: Any,
    run_id: str,
    *,
    outcomes: Sequence[Any],
    source_identifiers: Mapping[str, str] | None = None,
    source_fingerprints: Mapping[str, str] | None = None,
    is_live: bool = False,
) -> MaterializationReport:
    """Route validated, committed provider observations into canonical evidence.

    Every observation is written with its provenance and validation classification
    preserved. Trusted and quarantined reads are both persisted (so a quarantined
    read stays *visible* and distinguishable) but only a trusted read can later
    satisfy an engineering requirement (the envelope projection is the authority).

    The stored identity is the versioned evidence identity ``H(claim, acquisition)``.
    A distinct acquisition therefore coexists with an earlier reading of the same
    claim (so a stronger localized read is never discarded), while an identical
    re-acquisition is idempotent even if its classification string differs. An
    observation whose acquisition is incomplete or whose source-content fingerprint
    does not match the page is **refused** (no write), never guessed.
    """
    store = VisualStore(db)
    vrid = materialized_visual_run_id(run_id)
    source_identifiers = dict(source_identifiers or {})
    source_fingerprints = dict(source_fingerprints or {})
    considered = inserted = deduplicated = trusted = quarantined = refused = 0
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
        # A provider identity is mandatory *and* must not be the deterministic
        # producer name: otherwise the row would be classified as deterministic
        # evidence and could reach `verified_fact` (Phase 9 review, finding A1-F2).
        if (
            not page_uid
            or not task_provider
            or str(task_provider) == "deterministic"
        ):
            continue
        # The exact source *content* the reading was acquired from. The caller may
        # supply it (the DEV runtime passes the pinned snapshot's source
        # fingerprints); otherwise it is read from the canonical page row, so the
        # acquisition is always source-bound. A supplied value that *disagrees*
        # with the stored page source is a mismatch and fails closed.
        provided_fp = str(source_fingerprints.get(page_uid) or "")
        stored_fp = _page_source_sha(db, page_uid)
        # A supplied fingerprint must be *verifiable* against the canonical page;
        # if the page has no stored sha it cannot be checked, so fail closed. A
        # supplied/stored mismatch also fails closed (Phase 9 review, finding A1-F4).
        if provided_fp and (not stored_fp or provided_fp != stored_fp):
            refused += len(tuple(getattr(outcome, "observations", ()) or ()))
            continue
        source_fp = provided_fp or stored_fp
        region_meta = dict(getattr(outcome, "acquisition", None) or {})
        acquisition = acquisition_from(
            source_content_fingerprint=source_fp,
            page_uid=page_uid,
            region_key=str(getattr(task, "region_key", "") or ""),
            origin=str(getattr(task, "origin", "") or ""),
            task_kind=str(getattr(task, "task_kind", "") or ""),
            render_kind=str(region_meta.get("render_kind") or ""),
            image_sha256=str(region_meta.get("image_sha256") or ""),
            clip=region_meta.get("clip"),
            provider=task_provider,
            model=getattr(task, "model", None),
            prompt_version=str(getattr(task, "prompt_version", "") or ""),
            response_schema_version=str(
                getattr(task, "response_schema_version", "") or ""
            ),
            region_read_prompt_version=str(
                getattr(task, "region_read_prompt_version", "") or ""
            ),
        )
        if not acquisition.is_complete():
            # No source-content binding (or no page): the acquisition cannot be
            # reconciled safely, so refuse to write it rather than guess identity.
            n = len(tuple(getattr(outcome, "observations", ()) or ()))
            considered += n
            refused += n
            continue
        observations = tuple(getattr(outcome, "observations", ()) or ())
        for raw in observations:
            obs = _as_validated_observation(raw, page_uid)
            if obs is None:
                continue
            considered += 1
            _normalize_observation_for_persistence(obs)
            # Explicit source-region containment for a localized acquisition: the
            # reading must fall inside the crop that was actually sent. A localized
            # acquisition with no crop geometry fails closed (it cannot be shown to
            # be bounded), and a reading outside its crop is refused (Phase 9
            # review, finding F2). The whole-page-as-localized case is additionally
            # rejected by the DEV renderer (falls back to an overview) and by the
            # per-question coverage ledger's containment check.
            if (
                acquisition.render_kind == _LOCALIZED_RENDER_KIND
                and not _within_localized_crop(obs, acquisition)
            ):
                refused += 1
                continue
            # Identity = H(claim, acquisition); validation status is deliberately
            # excluded so a mere re-classification cannot fork the identity.
            obs.fingerprint = evidence_fingerprint(
                page_uid,
                observation_type=str(getattr(obs, "observation_type", "") or ""),
                text_seen=getattr(obs, "text_seen", None),
                target_identifier=getattr(obs, "target_identifier", None),
                normalized_value=getattr(obs, "normalized_value", None),
                pdf_x=getattr(obs, "pdf_x", None),
                pdf_y=getattr(obs, "pdf_y", None),
                acquisition=acquisition,
                comparison_group=getattr(obs, "comparison_group", None),
                comparison_role=getattr(obs, "comparison_role", None),
                derived=bool(getattr(obs, "derived", False)),
            )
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
                # Phase 9 (A1): the full, versioned acquisition provenance.
                "evidence_identity_version": V2_EVIDENCE_IDENTITY_VERSION,
                "acquisition": acquisition.to_dict(),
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

    reconciliation = reconcile(_observation_records(store, vrid)) if run_created else None
    if run_created:
        # All rows are committed and reconciled: the run's completion stamp is now
        # truthful. A crash before this point leaves the run ``running``.
        store.set_visual_run_status(vrid, "completed", completed=True)
    return MaterializationReport(
        visual_run_id=vrid,
        considered=considered,
        inserted=inserted,
        deduplicated=deduplicated,
        trusted=trusted,
        quarantined=quarantined,
        refused=refused,
        upgraded=reconciliation.upgraded_count if reconciliation else 0,
        superseded=sum(len(d.superseded_fingerprints) for d in reconciliation.decisions)
        if reconciliation else 0,
        conflicts=len(reconciliation.conflicts) if reconciliation else 0,
    )


__all__ = [
    "V2_EVIDENCE_MATERIALIZATION_VERSION",
    "MATERIALIZED_PHASE",
    "MaterializationReport",
    "materialized_visual_run_id",
    "existing_materialized_visual_run_id",
    "materialize_provider_outcomes",
]
