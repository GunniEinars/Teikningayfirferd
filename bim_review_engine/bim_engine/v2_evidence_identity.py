"""V2 Phase 9 — versioned observation evidence identity and reconciliation.

**Finding A1 (Phase 8 review §P.2#1).** The canonical observation identity was
``(visual_run_id, observation_fingerprint)`` where
``ValidatedObservation.compute_fingerprint`` derived the fingerprint only from the
page, the observation type, the verbatim text, the target identifier and the
rounded PDF coordinates. The validation *classification* was deliberately absent
(so a mere status change could not fork an identity) — but so was every trace of
the **acquisition** that produced the reading. A genuinely stronger acquisition of
the same claim (a trusted *localized crop* re-reading a short label that an earlier
whole-page overview could only quarantine) therefore produced the *same*
fingerprint and was silently discarded by ``INSERT OR IGNORE``.

This module separates, deterministically and versionably:

* the engineering **claim** — the page, the observation type, the verbatim text,
  the target identifier and the normalised value (what was seen);
* the **acquisition** — the source-content fingerprint, the source region/crop,
  the rendered-image generation identity, the provider task kind, the
  provider/model/prompt/schema/validator versions.

An observation's stored identity is ``H(claim, acquisition)``. Consequently:

* an identical acquisition (same source, same region/crop, same image, same
  versions) is idempotent **even if the validation classification differs** — a
  mere status-string change never manufactures an independent observation and
  never increases authority;
* a genuinely different acquisition **coexists**, so stronger evidence is never
  discarded;
* the weaker acquisition can never *replace* the stronger one: reconciliation
  selects the highest-authority acquisition per claim and reports the superseded
  ones;
* a subject observed with mutually different values is preserved and surfaced as
  a **conflict** (never resolved by vote, confidence or recency);
* a missing or source-mismatched acquisition **fails closed** (no write), and the
  page identity is part of both the claim and the acquisition, so a short label on
  another drawing can never receive evidence from the wrong page.

This module is **pure and off by default**: it performs no I/O, imports no
provider/scheduler, and is imported only by the opt-in V2 canonical
materialization adapter (itself reachable only from the ``BIM_V2_DEV`` DEV
runtime). It changes no legacy fingerprint: ``ValidatedObservation``'s shipped
``compute_fingerprint`` is left byte-identical for the V1 discovery path.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Sequence

from .constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    VALID_INCOMPLETE,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VALID_SHORT_LABEL_SUPPORTED,
    VALID_APPROXIMATE,
)
from .index_store import stable_hash
from .profiles import norm_identifier

#: Version of the observation-evidence identity scheme. Bump when the identity
#: inputs change materially: a task stored under a superseded scheme must never be
#: treated as equivalent to one under the current scheme.
V2_EVIDENCE_IDENTITY_VERSION = "1.0.0"
#: Version of the *claim* normalisation (what counts as "the same observed claim").
V2_EVIDENCE_CLAIM_VERSION = "1.0.0"
#: Version of the *acquisition* normalisation (what counts as "the same acquisition").
V2_EVIDENCE_ACQUISITION_VERSION = "1.0.0"

#: Validation statuses for a *model* reading that count as trusted.
_TRUSTED_STATUSES = frozenset({VALID_OK, VALID_APPROXIMATE, VALID_SHORT_LABEL_SUPPORTED})
#: Validation statuses that are explicitly rejected/quarantined (never a fact).
_REJECTED_STATUSES = frozenset({
    VALID_REJECTED, VALID_SCHEMA_ERROR, VALID_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT, VALID_INCOMPLETE,
})

#: Ordinal authority of a model reading (mirrors the envelope projection's order:
#: verified_fact > ai_supported_candidate > uncertain_observation > unsupported).
AUTHORITY_UNSUPPORTED = 0
AUTHORITY_UNCERTAIN = 1
AUTHORITY_CANDIDATE = 2
AUTHORITY_VERIFIED = 3


def authority_rank(validation_status: str, evidence_level: str | None = None) -> int:
    """The deterministic authority of one reading's validation classification.

    A *model* reading (the only producer this materialization path routes) can
    never reach ``verified_fact`` here: the ceiling is ``ai_supported_candidate``.
    ``evidence_level`` (the model's own ``evidence_localized``/``evidence_quarantined``
    structured hint) can only *lower* the rank, never raise it.
    """
    status = str(validation_status or "")
    if status in _REJECTED_STATUSES:
        return AUTHORITY_UNSUPPORTED
    if status not in _TRUSTED_STATUSES:
        return AUTHORITY_UNCERTAIN
    # A trusted model reading: quarantined/inference hints lower it.
    level = str(evidence_level or "")
    if level == "evidence_quarantined":
        return AUTHORITY_UNSUPPORTED
    if level == "evidence_model_inference":
        return AUTHORITY_UNCERTAIN
    return AUTHORITY_CANDIDATE


def authority_name(rank: int) -> str:
    return {
        AUTHORITY_UNSUPPORTED: EVID_UNSUPPORTED,
        AUTHORITY_UNCERTAIN: EVID_UNCERTAIN_OBSERVATION,
        AUTHORITY_CANDIDATE: EVID_AI_SUPPORTED_CANDIDATE,
        AUTHORITY_VERIFIED: "verified_fact",
    }.get(int(rank), EVID_UNCERTAIN_OBSERVATION)


def _rounded(value: Any) -> Any:
    if value is None:
        return None
    try:
        return round(float(value), 0)
    except (TypeError, ValueError):
        return None


def _canonical_value(value: Any) -> str:
    """A canonical, order-independent rendering of a normalised value.

    A dict/list value must serialise identically regardless of insertion order, or
    a durable replay would recompute a different claim and fail to dedupe.
    """
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return str(value)


def claim_key(
    page_uid: str,
    *,
    observation_type: str,
    text_seen: str | None,
    target_identifier: str | None,
    normalized_value: Any = None,
    pdf_x: float | None = None,
    pdf_y: float | None = None,
) -> str:
    """``H(claim)`` — what was observed, independent of how it was acquired.

    The rounded source coordinate is part of the claim (as it was in the shipped
    legacy fingerprint): two readings of the same text at *different* coordinates
    are different subjects and must not collapse into one identity (Phase 9 review,
    finding A1-F1).
    """
    return stable_hash(
        "v2-obs-claim",
        V2_EVIDENCE_CLAIM_VERSION,
        str(page_uid or ""),
        norm_identifier(observation_type or ""),
        norm_identifier(text_seen or ""),
        norm_identifier(target_identifier or ""),
        norm_identifier(_canonical_value(normalized_value)),
        "" if pdf_x is None else str(_rounded(pdf_x)),
        "" if pdf_y is None else str(_rounded(pdf_y)),
    )


@dataclass(frozen=True)
class AcquisitionIdentity:
    """The evidence *acquisition event* that produced one reading (versioned).

    Every field is a material discriminator of "how this reading was obtained".
    ``digest`` collapses them (with the acquisition scheme version) into the
    acquisition part of the observation identity.
    """

    source_content_fingerprint: str
    page_uid: str
    region_key: str
    origin: str
    task_kind: str
    render_kind: str
    image_sha256: str
    crop_x0: float | None = None
    crop_y0: float | None = None
    crop_x1: float | None = None
    crop_y1: float | None = None
    provider: str | None = None
    model: str | None = None
    prompt_version: str = ""
    response_schema_version: str = ""
    region_read_prompt_version: str = ""
    validator_version: str = V2_EVIDENCE_IDENTITY_VERSION

    def to_dict(self) -> dict:
        return {
            "acquisition_version": V2_EVIDENCE_ACQUISITION_VERSION,
            "source_content_fingerprint": self.source_content_fingerprint,
            "page_uid": self.page_uid,
            "region_key": self.region_key,
            "origin": self.origin,
            "task_kind": self.task_kind,
            "render_kind": self.render_kind,
            "image_sha256": self.image_sha256,
            "crop_x0": self.crop_x0,
            "crop_y0": self.crop_y0,
            "crop_x1": self.crop_x1,
            "crop_y1": self.crop_y1,
            "provider": self.provider,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "response_schema_version": self.response_schema_version,
            "region_read_prompt_version": self.region_read_prompt_version,
            "validator_version": self.validator_version,
        }

    def digest(self) -> str:
        return stable_hash(
            "v2-obs-acquisition",
            V2_EVIDENCE_ACQUISITION_VERSION,
            self.source_content_fingerprint or "",
            self.page_uid or "",
            self.region_key or "",
            self.origin or "",
            self.task_kind or "",
            self.render_kind or "",
            self.image_sha256 or "",
            "" if self.crop_x0 is None else str(round(float(self.crop_x0), 2)),
            "" if self.crop_y0 is None else str(round(float(self.crop_y0), 2)),
            "" if self.crop_x1 is None else str(round(float(self.crop_x1), 2)),
            "" if self.crop_y1 is None else str(round(float(self.crop_y1), 2)),
            self.provider or "",
            self.model or "",
            self.prompt_version or "",
            self.response_schema_version or "",
            self.region_read_prompt_version or "",
            self.validator_version or "",
        )

    def is_complete(self) -> bool:
        """A usable acquisition has a real source-content fingerprint and a page.

        Fail-closed gate: without the source-content fingerprint a source mismatch
        could never be detected, so the acquisition is refused rather than guessed.
        The image identity is a material *discriminator* in the identity digest (an
        absent image yields a distinct identity from a present one) but is not
        required for source binding.
        """
        return bool(
            self.source_content_fingerprint and self.page_uid
        )


def evidence_fingerprint(
    page_uid: str,
    *,
    observation_type: str,
    text_seen: str | None,
    target_identifier: str | None,
    normalized_value: Any,
    acquisition: AcquisitionIdentity,
    pdf_x: float | None = None,
    pdf_y: float | None = None,
    comparison_group: str | None = None,
    comparison_role: str | None = None,
    derived: bool = False,
) -> str:
    """The stored observation identity: ``H(claim, acquisition)``.

    The validation classification is intentionally **not** an input: a re-run of
    the same acquisition under a different classification is the same evidence.
    """
    parts: list = [
        "vobs9",
        V2_EVIDENCE_IDENTITY_VERSION,
        claim_key(
            page_uid,
            observation_type=observation_type,
            text_seen=text_seen,
            target_identifier=target_identifier,
            normalized_value=normalized_value,
            pdf_x=pdf_x,
            pdf_y=pdf_y,
        ),
        acquisition.digest(),
    ]
    if comparison_group is not None or comparison_role is not None:
        parts.append(comparison_group or "")
        parts.append(comparison_role or "")
    if derived:
        parts.append("derived")
    return stable_hash(*parts)


def subject_key(
    page_uid: str,
    *,
    observation_type: str,
    pdf_x: float | None,
    pdf_y: float | None,
    element_identifier: str | None = None,
) -> str:
    """A *subject* anchor for conflict detection (independent of the value read).

    Two readings that share a subject but disagree on the value are a genuine
    contradiction and must both survive; two readings of the same subject with the
    same value are duplicate/upgraded acquisitions of one claim.
    """
    ident = norm_identifier(element_identifier or "")
    if ident:
        return stable_hash("v2-obs-subject", str(page_uid or ""), "el", ident)
    return stable_hash(
        "v2-obs-subject",
        str(page_uid or ""),
        "loc",
        norm_identifier(observation_type or ""),
        "" if pdf_x is None else str(_rounded(pdf_x)),
        "" if pdf_y is None else str(_rounded(pdf_y)),
    )


@dataclass(frozen=True)
class ClaimDecision:
    """The deterministic reconciliation of one claim across its acquisitions."""

    claim_key: str
    subject_key: str
    selected_fingerprint: str
    selected_authority: int
    selected_validation_status: str
    superseded_fingerprints: tuple[str, ...]
    upgraded: bool  # a *different* acquisition strictly stronger than an earlier one


@dataclass(frozen=True)
class Conflict:
    """A subject observed with mutually different values (never auto-resolved)."""

    subject_key: str
    claim_keys: tuple[str, ...]
    authorities: tuple[int, ...]


@dataclass(frozen=True)
class Reconciliation:
    decisions: tuple[ClaimDecision, ...] = ()
    conflicts: tuple[Conflict, ...] = ()

    @property
    def upgraded_count(self) -> int:
        return sum(1 for d in self.decisions if d.upgraded)

    def to_dict(self) -> dict:
        return {
            "identity_version": V2_EVIDENCE_IDENTITY_VERSION,
            "decisions": [
                {
                    "claim_key": d.claim_key,
                    "subject_key": d.subject_key,
                    "selected_fingerprint": d.selected_fingerprint,
                    "selected_authority": d.selected_authority,
                    "selected_authority_name": authority_name(d.selected_authority),
                    "selected_validation_status": d.selected_validation_status,
                    "superseded": list(d.superseded_fingerprints),
                    "upgraded": d.upgraded,
                }
                for d in self.decisions
            ],
            "conflicts": [
                {
                    "subject_key": c.subject_key,
                    "claim_keys": list(c.claim_keys),
                    "authorities": list(c.authorities),
                }
                for c in self.conflicts
            ],
        }


@dataclass(frozen=True)
class ObservationRecord:
    """The minimal, read-only projection reconciliation needs from a stored row."""

    fingerprint: str
    claim_key: str
    subject_key: str
    authority: int
    validation_status: str


def reconcile(records: Sequence[ObservationRecord]) -> Reconciliation:
    """Deterministically reconcile stored observations of one canonical run.

    * per claim: the highest-authority acquisition is *selected*; every other
      acquisition of the same claim is *superseded* (never deleted), so a weaker
      acquisition can never replace a stronger one;
    * ``upgraded`` is true exactly when the selected acquisition has strictly
      higher authority than an earlier, *different* acquisition of the same claim
      (identity differs) — a same-acquisition re-classification cannot set it;
    * per subject: more than one distinct claim value is a preserved **conflict**.
    """
    by_claim: dict[str, list[ObservationRecord]] = {}
    for r in records:
        by_claim.setdefault(r.claim_key, []).append(r)

    decisions: list[ClaimDecision] = []
    for claim in sorted(by_claim):
        members = sorted(
            by_claim[claim],
            key=lambda r: (-r.authority, r.fingerprint),
        )
        selected = members[0]
        superseded = tuple(m.fingerprint for m in members[1:])
        # "upgraded" requires a *distinct* acquisition strictly below the selection
        # (a re-classification of the same fingerprint is not an upgrade). This
        # reports that a stronger acquisition now dominates a distinct weaker one; it
        # does not encode arrival order (records carry no timestamp), so it can be
        # true whether the stronger or the weaker acquisition arrived first.
        upgraded = any(
            m.fingerprint != selected.fingerprint and m.authority < selected.authority
            for m in members
        )
        decisions.append(
            ClaimDecision(
                claim_key=claim,
                subject_key=selected.subject_key,
                selected_fingerprint=selected.fingerprint,
                selected_authority=selected.authority,
                selected_validation_status=selected.validation_status,
                superseded_fingerprints=superseded,
                upgraded=upgraded,
            )
        )

    by_subject: dict[str, list[ObservationRecord]] = {}
    for r in records:
        by_subject.setdefault(r.subject_key, []).append(r)
    conflicts: list[Conflict] = []
    for subject in sorted(by_subject):
        claims = sorted({r.claim_key for r in by_subject[subject]})
        if len(claims) > 1:
            authorities = tuple(
                max(r.authority for r in by_subject[subject] if r.claim_key == c)
                for c in claims
            )
            conflicts.append(
                Conflict(
                    subject_key=subject, claim_keys=tuple(claims),
                    authorities=authorities,
                )
            )
    return Reconciliation(decisions=tuple(decisions), conflicts=tuple(conflicts))


def acquisition_from(
    *,
    source_content_fingerprint: str,
    page_uid: str,
    region_key: str,
    origin: str,
    task_kind: str,
    render_kind: str,
    image_sha256: str,
    clip: Sequence[float] | None = None,
    provider: str | None = None,
    model: str | None = None,
    prompt_version: str = "",
    response_schema_version: str = "",
    region_read_prompt_version: str = "",
    validator_version: str = V2_EVIDENCE_IDENTITY_VERSION,
) -> AcquisitionIdentity:
    """Build an :class:`AcquisitionIdentity` from a dispatch's provenance.

    ``clip`` is the render clip (PDF points, unrotated frame); it is optional and
    bound only when present so an acquisition that lacks crop geometry is still
    representable (and still distinguishable by its image identity).
    """
    x0 = y0 = x1 = y1 = None
    if clip is not None and len(clip) == 4:
        try:
            x0, y0, x1, y1 = (round(float(v), 2) for v in clip)
        except (TypeError, ValueError):  # pragma: no cover - defensive
            x0 = y0 = x1 = y1 = None
    return AcquisitionIdentity(
        source_content_fingerprint=str(source_content_fingerprint or ""),
        page_uid=str(page_uid or ""),
        region_key=str(region_key or ""),
        origin=str(origin or ""),
        task_kind=str(task_kind or ""),
        render_kind=str(render_kind or ""),
        image_sha256=str(image_sha256 or ""),
        crop_x0=x0, crop_y0=y0, crop_x1=x1, crop_y1=y1,
        provider=provider, model=model,
        prompt_version=str(prompt_version or ""),
        response_schema_version=str(response_schema_version or ""),
        region_read_prompt_version=str(region_read_prompt_version or ""),
        validator_version=str(validator_version or ""),
    )


__all__ = [
    "V2_EVIDENCE_IDENTITY_VERSION",
    "V2_EVIDENCE_CLAIM_VERSION",
    "V2_EVIDENCE_ACQUISITION_VERSION",
    "AUTHORITY_UNSUPPORTED",
    "AUTHORITY_UNCERTAIN",
    "AUTHORITY_CANDIDATE",
    "AUTHORITY_VERIFIED",
    "authority_rank",
    "authority_name",
    "claim_key",
    "subject_key",
    "AcquisitionIdentity",
    "evidence_fingerprint",
    "ObservationRecord",
    "ClaimDecision",
    "Conflict",
    "Reconciliation",
    "reconcile",
    "acquisition_from",
]
