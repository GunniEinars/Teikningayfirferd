"""Route V2 engineering *candidates* into the existing persisted findings contract.

The integrated V2 engineering pass (``bim_engine.v2_dev_runtime``) already
materializes its validated model observations into the canonical
``visual_observations`` store (:mod:`bim_engine.v2_evidence_materialization`).
What it did **not** do — the remaining integration gap this module closes — is
persist its deterministic-synthesis *candidates* into the shipped
``visual_findings`` table, so the existing Drawing Review contract
(:mod:`bim_engine.review_contract`), the PDF report and the desktop results view
can display them.

This is the **smallest correct adapter**:

* **no second evidence model** — the rows are the shipped ``visual_findings``
  rows, read back by ``review_contract``/``visual_reporting`` unchanged;
* **no new authority** — a candidate's authority is preserved verbatim in its
  ``comparison`` payload (``evidence_authority`` = ``ai_supported_candidate`` for
  any model-localized side, ``verified_native`` otherwise) and the row keeps the
  shipped ``machine_inference_not_human_confirmed`` trust level; a human still
  reviews every finding;
* **no promotion** — the candidate's own category/severity/confidence are used
  as-is (``build_dimension_candidate`` already marks a dimension conflict as
  advisory ``inquiry`` and never a confirmed defect).

Idempotency: the candidate fingerprint is the deterministic identity
``H(category, element, direction, source, target, value, value)`` produced by
``skill_dimension.build_dimension_candidate`` and ``upsert_visual_finding`` is
keyed on ``(run_id, fingerprint)``, so replaying the same evidence inserts
nothing new and never duplicates a finding.

Off by default: nothing imports this module except the opt-in V2 runtime path
(which itself fails closed unless the DEV gate and an authorized synthetic root
are set).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .constants import CONF_POSSIBLE, SEV_INQUIRY
from .v2_evidence_materialization import materialized_visual_run_id
from .visual_store import VisualStore

#: The adapter version (a behavioural change bumps this; it participates in no
#: durable identity yet, so no committed row is orphaned by an upgrade).
V2_FINDING_MATERIALIZATION_VERSION = "1.2.0"


@dataclass(frozen=True)
class FindingMaterializationReport:
    """The honest, idempotent accounting of one finding-materialization pass."""

    visual_run_id: str
    considered: int
    inserted: int
    updated: int
    skipped: int
    #: The persisted ``visual_finding_id`` values produced/refreshed (insert or
    #: refresh), so a caller can point a reviewer at the exact rows.
    finding_ids: tuple[int, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding_materialization_version": V2_FINDING_MATERIALIZATION_VERSION,
            "visual_run_id": self.visual_run_id,
            "considered": self.considered,
            "inserted": self.inserted,
            "updated": self.updated,
            "skipped": self.skipped,
            "finding_ids": list(self.finding_ids),
        }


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
    """Ensure the canonical materialized visual run exists (single authoritative behaviour).

    Delegates to the *evidence* materializer so both the observation and finding
    routes create the run with identical metadata (in particular a consistent
    ``skills_enabled`` flag); the materialized run is a projection of the V2 pass,
    not a skills run, and whichever route runs first must not change that.
    """
    from .v2_evidence_materialization import _ensure_visual_run as _ensure_evidence_run

    _ensure_evidence_run(
        store, vrid, run_id, provider=provider, model=model,
        prompt_version=prompt_version,
        response_schema_version=response_schema_version, is_live=is_live,
    )


def _text(payload: Mapping[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    text = str(value)
    return text if text else None


def _materialize_candidate_findings_pass(
    db: Any,
    run_id: str,
    candidates: Sequence[Any],
    *,
    provider: str | None,
    model: str | None,
    prompt_version: str,
    response_schema_version: str,
    is_live: bool = False,
) -> FindingMaterializationReport:
    """Persist V2 synthesis *candidate* payloads into the ``visual_findings`` table.

    Only payloads whose ``kind`` is ``candidate`` are considered (a synthesized
    candidate dict carries its own display text, comparison and fingerprint). A
    payload missing an identity or an element is skipped — never guessed.
    """
    store = VisualStore(db)
    vrid = materialized_visual_run_id(run_id)
    considered = inserted = updated = skipped = 0
    ids: list[int] = []
    run_created = False
    for candidate in candidates:
        payload = dict(getattr(candidate, "payload", None) or {})
        if str(payload.get("kind") or "") != "candidate":
            continue
        considered += 1
        fingerprint = str(payload.get("fingerprint") or "")
        source_page_uid = str(payload.get("source_page_uid") or "")
        if not fingerprint or not source_page_uid:
            # A candidate without a stable identity or a source page cannot be
            # shown as evidence; skip rather than invent either.
            skipped += 1
            continue
        comparison = dict(payload.get("comparison") or {})
        # Preserve the candidate's evidence authority verbatim alongside its
        # comparison so the UI/report can distinguish a native-verified conflict
        # from an AI-interpreted one without a second trust model.
        comparison["evidence_class"] = str(
            getattr(candidate, "evidence_class", "") or comparison.get("evidence_class") or ""
        )
        deterministic_native = False
        # Explicit deterministic provenance: a deterministic V2 dimension
        # candidate is not a provider/visual finding even though the V2 runtime
        # supplied a provider object to this materializer. Other synthesis
        # candidates keep their own origin.
        if (
            str(comparison.get("origin") or "") == "skill:dimension_consistency"
            or str(payload.get("skill_id") or "") == "dimension_consistency"
        ):
            comparison.setdefault("pipeline", "v2_deterministic")
            # ``evidence_authority`` is the dimension skill's own admission
            # statement. Derive the class from it instead of trusting a generic
            # candidate default: a verified native comparison must not be
            # projected as unvalidated/AI merely because it passed through V2.
            authority_class = {
                "verified_native": "verified",
                "ai_supported_candidate": "interpreted",
                "no_source_evidence": "unvalidated",
            }.get(str(comparison.get("evidence_authority") or ""))
            if authority_class:
                comparison["evidence_class"] = authority_class
            deterministic_native = comparison["evidence_class"] == "verified"
        if not run_created:
            _ensure_visual_run(
                store, vrid, run_id, provider=provider, model=model,
                prompt_version=prompt_version,
                response_schema_version=response_schema_version, is_live=is_live,
            )
            run_created = True
        title_is = _text(payload, "title_is") or "Mögulegt ósamræmi í málsetningu"
        uncertainty_is = _text(payload, "uncertainty_is")
        if deterministic_native:
            # The generic dimension-skill title says "Sjónrænt" (visual), which is
            # false for a native-verified type-level comparison. Keep the
            # operator-facing wording mechanical and scope-explicit.
            title_is = (
                "Mögulegt ósamræmi í málsetningu milli teikninga (gerðarstig)"
            )
            if not uncertainty_is or "skilgreindri gerð" not in uncertainty_is:
                uncertainty_is = (
                    (uncertainty_is or "")
                    + " Samanburðurinn er á skilgreindri gerð, ekki einstakri "
                    "einingu; hann staðfestir ekki hönnunarvillu og er aðeins "
                    "vísbending sem þarf verkfræðilega yfirferð."
                ).strip()
        vid, is_new = store.upsert_visual_finding(
            vrid,
            run_id,
            fingerprint=fingerprint,
            category=str(payload.get("category") or "conflicting_dimension"),
            confidence=_text(payload, "confidence") or CONF_POSSIBLE,
            severity=_text(payload, "severity") or SEV_INQUIRY,
            title_is=title_is,
            summary_is=_text(payload, "summary_is") or "",
            detail_is=_text(payload, "detail_is"),
            reviewer_action_is=_text(payload, "reviewer_action_is"),
            uncertainty_is=uncertainty_is,
            source_identifier=_text(payload, "source_identifier"),
            source_page_uid=source_page_uid,
            target_identifiers=list(payload.get("target_identifiers") or []),
            target_page_uids=list(payload.get("target_page_uids") or []),
            comparison=comparison,
            observation_id=None,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
            response_schema_version=response_schema_version,
            duplicate_of_finding_id=None,
            duplicate_group_key=None,
            skill_id=_text(payload, "skill_id"),
            skill_version=_text(payload, "skill_version"),
        )
        ids.append(int(vid))
        if is_new:
            inserted += 1
        else:
            updated += 1
    return FindingMaterializationReport(
        visual_run_id=vrid,
        considered=considered,
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        finding_ids=tuple(ids),
    )


def materialize_candidate_findings(
    db: Any,
    run_id: str,
    candidates: Sequence[Any],
    *,
    provider: str | None,
    model: str | None,
    prompt_version: str,
    response_schema_version: str,
    is_live: bool = False,
) -> FindingMaterializationReport:
    """Materialize candidates and finalize the materialization pass' own run.

    The canonical ``v2_canonical_materialization`` visual run is a durable record
    of the pass, so it must reach a terminal state exactly like the evidence and
    comparison runs. Finalization is scoped to the deterministic run id owned by
    this materialization and happens only after every finding write succeeded.
    On an error or interruption the same owned run is marked ``failed`` (never
    completed) and the exception is re-raised. A hard process kill leaves the
    row ``running``; a later idempotent resume reuses that same run and completes
    it, never creating a duplicate run or duplicate finding.
    """
    store = VisualStore(db)
    vrid = materialized_visual_run_id(run_id)
    try:
        report = _materialize_candidate_findings_pass(
            db,
            run_id,
            candidates,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
            response_schema_version=response_schema_version,
            is_live=is_live,
        )
    except BaseException:
        # Only the run owned by this materialization is touched. A run created
        # by the evidence pass for the same V2 projection may already exist; a
        # failed finding projection still means the canonical materialization
        # did not complete, so its durable state must say so.
        if store.get_visual_run(vrid) is not None:
            store.set_visual_run_status(vrid, "failed")
        raise
    if report.considered > 0 and store.get_visual_run(vrid) is not None:
        store.set_visual_run_status(vrid, "completed", completed=True)
    return report


__all__ = [
    "V2_FINDING_MATERIALIZATION_VERSION",
    "FindingMaterializationReport",
    "materialize_candidate_findings",
]
