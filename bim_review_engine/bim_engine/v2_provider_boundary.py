"""V2 Phase 5 — provider integration boundary (off by default; no live dispatch).

V2 must use the **existing authorized provider infrastructure**, not a second
independent provider pipeline. This module therefore does *not* implement a
provider client or a dispatch loop. It only produces a versioned, provenance-
complete **dispatch-intent plan** for the follow-ups a run has *already*
justified, so that:

* the exact provider/prompt/reasoning/output-size configuration a future call
  would use is recorded (provenance, not a call);
* two independently routed specialists can never independently authorize
  equivalent provider work (one intent per region, fail-closed);
* nothing is transmitted: :data:`V2_PROVIDER_DISPATCH_ENABLED` is ``False`` and
  :meth:`ProviderDispatchPlan.dispatch_allowed` is always ``False`` here.

This is the boundary for a *future* live synthetic qualification experiment (see
``PHASE5_V2_REPORT.md``). It **makes no network call** and reads no secret. Note
that it imports :mod:`bim_engine.vision` for the pure
:func:`resolve_max_output_tokens` helper, and that module's *import* pulls in
``urllib``/``socket`` transitively; importing this boundary therefore does not
itself open a socket, but it is not a network-import-free module. It does not
import the orchestrator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION
from .index_store import stable_hash
from .vision import resolve_max_output_tokens

V2_PROVIDER_BOUNDARY_VERSION = "1.0.0"
#: Dispatch is never enabled here: a separate, explicit authorization is required
#: before any live call (AGENTS.md: no unauthorized cloud transmission).
V2_PROVIDER_DISPATCH_ENABLED = False

#: Version of the V2 region-read *request contract* (the user prompt that names the
#: exact region/question and carries the mandatory evidence-field schema). It is
#: part of the request *identity* below: a task dispatched under a superseded
#: contract must never be treated as equivalent to one under the current contract,
#: otherwise a stale (e.g. unusable-schema) result could be reused as current.
#: Bumped when the region-read prompt/schema contract changes materially.
V2_REGION_READ_PROMPT_VERSION = "2.0.0"


@dataclass(frozen=True)
class ProviderDispatchPlan:
    """What a future, authorized provider call *would* be (never a call)."""

    request_fingerprint: str
    question_id: str
    region_key: str
    origin: str
    provider: str
    model: str | None
    prompt_version: str
    response_schema_version: str
    thinking: bool | None
    reasoning_effort: str | None
    max_output_tokens: int
    authorized: bool
    dispatch_allowed: bool
    #: The version of the V2 region-read request contract this task is built under.
    region_read_prompt_version: str = V2_REGION_READ_PROMPT_VERSION

    def to_dict(self) -> dict:
        return {
            "request_fingerprint": self.request_fingerprint,
            "question_id": self.question_id,
            "region_key": self.region_key,
            "origin": self.origin,
            "provider": self.provider,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "response_schema_version": self.response_schema_version,
            "thinking": self.thinking,
            "reasoning_effort": self.reasoning_effort,
            "max_output_tokens": self.max_output_tokens,
            "authorized": self.authorized,
            "dispatch_allowed": self.dispatch_allowed,
            "region_read_prompt_version": self.region_read_prompt_version,
        }


@dataclass(frozen=True)
class ProviderBoundaryReport:
    """The measured provider boundary for one orchestration (no dispatch)."""

    boundary_version: str
    plans: tuple[ProviderDispatchPlan, ...]
    necessary_regions: tuple[str, ...]
    deduplicated_regions: tuple[str, ...]
    provider_requests: int
    live: bool

    def to_dict(self) -> dict:
        return {
            "boundary_version": self.boundary_version,
            "plans": [p.to_dict() for p in self.plans],
            "necessary_regions": list(self.necessary_regions),
            "deduplicated_regions": list(self.deduplicated_regions),
            "provider_requests": self.provider_requests,
            "live": self.live,
        }


def _request_fingerprint(
    *, question_id: str, region_key: str, provider: str, model: str | None,
    thinking: bool | None, reasoning_effort: str | None, max_output_tokens: int,
    evidence_digest: str,
) -> str:
    return stable_hash(
        "v2-provider-dispatch",
        V2_PROVIDER_BOUNDARY_VERSION,
        # The versioned provenance is part of the identity: a request under a
        # superseded prompt/schema must never be considered equivalent to a new
        # one (otherwise a stale result would be reused and billed as current).
        PROMPT_VERSION, VISUAL_SCHEMA_VERSION, V2_REGION_READ_PROMPT_VERSION,
        question_id, region_key, provider, model or "", str(thinking),
        reasoning_effort or "", str(max_output_tokens), evidence_digest,
    )


def plan_provider_dispatch(
    execution: Any,
    vision_config: Any,
    *,
    task_kind: str = "follow_up_inspection",
    evidence_digest: str | None = None,
) -> ProviderBoundaryReport:
    """Record the dispatch-intent plan for a run's *necessary* follow-ups.

    One intent per region, regardless of how many specialists proposed a question
    about it, so equivalent provider work can never be authorized twice. Nothing
    is dispatched: every plan is ``dispatch_allowed=False`` and
    ``provider_requests`` is necessarily ``0``.
    """
    authorized = bool(getattr(vision_config, "authorized", False))
    provenance = (
        vision_config.provenance()
        if hasattr(vision_config, "provenance") else {}
    )
    provider = str(provenance.get("provider") or "")
    model = provenance.get("model")
    thinking = getattr(vision_config, "thinking", None)
    reasoning_effort = getattr(vision_config, "reasoning_effort", None)
    max_output_tokens = resolve_max_output_tokens(
        task_kind,
        getattr(vision_config, "max_output_tokens", None),
        thinking=thinking,
        reasoning_effort=reasoning_effort,
    )
    digest = evidence_digest or str(getattr(execution, "snapshot_id", "") or "")

    proposals: Sequence[Any] = getattr(execution, "follow_up", ()) or ()
    plans: list[ProviderDispatchPlan] = []
    necessary_regions: list[str] = []
    deduplicated: list[str] = []
    # Group by region first, so the decision (authorize once / deduplicate) is
    # independent of the order in which specialists proposed their questions.
    by_region: dict[str, list[Any]] = {}
    for proposal in proposals:
        by_region.setdefault(proposal.region_key, []).append(proposal)
    for region in sorted(by_region):
        members = by_region[region]
        authoritative = next((m for m in members if m.necessary), None)
        if authoritative is None:
            # Nothing justified a read of this region: keep the region visible
            # as deduplicated/non-necessary, and authorize no work for it.
            deduplicated.append(region)
            continue
        # A region is authorized at most once, no matter how many specialists
        # proposed an equivalent question about it.
        necessary_regions.append(region)
        plans.append(
            ProviderDispatchPlan(
                request_fingerprint=_request_fingerprint(
                    question_id=authoritative.question_id, region_key=region,
                    provider=provider, model=model, thinking=thinking,
                    reasoning_effort=reasoning_effort,
                    max_output_tokens=max_output_tokens, evidence_digest=digest,
                ),
                question_id=authoritative.question_id,
                region_key=region,
                origin=authoritative.origin,
                provider=provider,
                model=model,
                prompt_version=PROMPT_VERSION,
                response_schema_version=VISUAL_SCHEMA_VERSION,
                thinking=thinking,
                reasoning_effort=reasoning_effort,
                max_output_tokens=max_output_tokens,
                authorized=authorized,
                # Fail closed: dispatch is disabled unless a future phase enables
                # it explicitly *and* the operator authorized a live call.
                dispatch_allowed=bool(V2_PROVIDER_DISPATCH_ENABLED and authorized),
                region_read_prompt_version=V2_REGION_READ_PROMPT_VERSION,
            )
        )
    return ProviderBoundaryReport(
        boundary_version=V2_PROVIDER_BOUNDARY_VERSION,
        plans=tuple(plans),
        necessary_regions=tuple(necessary_regions),
        deduplicated_regions=tuple(sorted(set(deduplicated))),
        provider_requests=0,
        live=False,
    )
