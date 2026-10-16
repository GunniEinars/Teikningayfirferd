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
V2_FINDING_MATERIALIZATION_VERSION = "1.0.0"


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
    """Create the canonical materialized visual run once (idempotent)."""
    from .constants import SCHEMA_VERSION
    from .v2_evidence_materialization import (
        MATERIALIZED_PHASE,
        V2_EVIDENCE_MATERIALIZATION_VERSION,
    )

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
            notes="V2 engineering findings materialized from the integrated runtime",
            skills_enabled=True,
        )
    except Exception:
        if store.get_visual_run(vrid) is None:
            raise


def _text(payload: Mapping[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    text = str(value)
    return text if text else None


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
        if not run_created:
            _ensure_visual_run(
                store, vrid, run_id, provider=provider, model=model,
                prompt_version=prompt_version,
                response_schema_version=response_schema_version, is_live=is_live,
            )
            run_created = True
        vid, is_new = store.upsert_visual_finding(
            vrid,
            run_id,
            fingerprint=fingerprint,
            category=str(payload.get("category") or "conflicting_dimension"),
            confidence=_text(payload, "confidence") or CONF_POSSIBLE,
            severity=_text(payload, "severity") or SEV_INQUIRY,
            title_is=_text(payload, "title_is") or "Möguleg ósamræmi í málsetningu",
            summary_is=_text(payload, "summary_is") or "",
            detail_is=_text(payload, "detail_is"),
            reviewer_action_is=_text(payload, "reviewer_action_is"),
            uncertainty_is=_text(payload, "uncertainty_is"),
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


__all__ = [
    "V2_FINDING_MATERIALIZATION_VERSION",
    "FindingMaterializationReport",
    "materialize_candidate_findings",
]
