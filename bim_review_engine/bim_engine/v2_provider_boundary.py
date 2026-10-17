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

V2_PROVIDER_BOUNDARY_VERSION = "2.0.0"
#: Dispatch is never enabled here: a separate, explicit authorization is required
#: before any live call (AGENTS.md: no unauthorized cloud transmission).
V2_PROVIDER_DISPATCH_ENABLED = False

#: Version of the V2 region-read *request contract* (the user prompt that names the
#: exact region/question and carries the mandatory evidence-field schema). It is
#: part of the request *identity* below: a task dispatched under a superseded
#: contract must never be treated as equivalent to one under the current contract,
#: otherwise a stale (e.g. unusable-schema) result could be reused as current.
#: Bumped when the region-read prompt/schema contract changes materially.
#: 3.0.0 (corrective action) adds the versioned localized coordinate contract:
#: the exact supplied image width/height, the top-left pixel origin and an
#: explicit declared normalized ``[0, 1]`` coordinate space plus a normalized
#: bounding box, so a model that cannot answer in the crop's own pixel frame can
#: still return a deterministically mappable location. Everything else is
#: unchanged; the shipped containment validator remains the sole authority.
#: 3.1.0 (E-1) adds the localized *dimension binding* contract: for a dimension /
#: elevation reading the model must also report the element it measures
#: (``element_identifier``, e.g. a grid span), its ``property`` and its ``unit``
#: when printed, so a validated localized reading can be associated with a specific
#: engineering element. A reading whose element cannot be identified stays an
#: observation and is never compared.
#: 3.2.0 (visual-to-element binding) makes the *evidence* for that association
#: explicit: the model must also report every visible grid-axis label inside the
#: crop as its own located observation (``visible_text`` with a coordinate), and
#: the engine verifies the declared span against those located labels
#: (:mod:`bim_engine.v2_element_binding`). A declared element is never accepted on
#: its own; an isolated number with no located bounding labels is never bound.
#: 3.3.0 (schema alignment) advertises a **versioned extension** of the discovery
#: schema that actually documents the ``element_identifier`` / ``property`` /
#: ``unit`` / coordinate fields the pipeline consumes (the shared, frozen schema
#: only documented ``target_identifier``, which the live model — correctly following
#: the advertised schema — used for the grid span, so the adapter saw no element).
#: ``target_identifier`` keeps its distinct cross-reference meaning; the fixture's
#: ``GRID A-B`` example is removed from the rendered prompt.
#: 3.4.0 (relationship reliability) makes the axis-family rule explicit: a grid
#: span is bounded by TWO labels of the SAME family (two letters → a horizontal
#: span; two numerals → a vertical span). The model must not mix a letter with a
#: numeral, must not use a section-marker numeral or detail number as an axis
#: label, and must prefer a null ``element_identifier`` over a mixed span. The
#: engine then reconstructs the measured span from the located labels alone
#: (:func:`bim_engine.v2_element_binding.reconstruct_span_binding`) when the
#: declaration is absent or inconsistent — the live ``GRID 1 - B`` shape.
#: 3.5.0 asks the model for an explicit ``comparison_type`` and the printed
#: datum of tagged levels, so a request's durable identity distinguishes the old
#: and new prompt contract.
V2_REGION_READ_PROMPT_VERSION = "3.5.0"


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
    #: Phase 9 (A2): the requested work kind and the source/region identity the
    #: request fingerprint is bound to. Retained for provenance so a reviewer can
    #: see exactly *what* a request's stable identity was computed from.
    task_kind: str = "follow_up_inspection"
    region_digest: str = ""
    source_digest: str = ""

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
            "task_kind": self.task_kind,
            "region_digest": self.region_digest,
            "source_digest": self.source_digest,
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
    *, question_id: str, region_key: str, region_digest: str, task_kind: str,
    provider: str, model: str | None,
    thinking: bool | None, reasoning_effort: str | None, max_output_tokens: int,
    source_digest: str,
) -> str:
    """The stable, versioned identity of one provider request.

    Phase 9 (A2): the identity is determined by the **authorized source and the
    requested visual work**, never by mutable intermediate projection state:

    * ``source_digest`` — a *source-content* identity (the drawing bytes under the
      projection scheme), **not** ``EvidenceSnapshot.fingerprint()``, which embeds
      the derived envelope set (and therefore the materialized ``visual_run_id``)
      and thus changes when a paid result is materialized;
    * ``region_key``/``region_digest`` — the page-bound region and its requested
      crop/geometry, so two different crops (or an overview vs a localized read)
      are never considered equivalent;
    * ``task_kind`` — the requested work kind;
    * the provider/model/reasoning/output settings and the prompt/schema/contract
      versions, so a request under a superseded contract is never reused as
      current.

    A crash that changes only the derived evidence state therefore reproduces this
    identity exactly, and the already-committed paid result is reused instead of
    being dispatched (and billed) again.
    """
    from .v2_localized_contract import LOCALIZED_CONTRACT_VERSION
    from .v2_response_schema import V2_RESPONSE_SCHEMA_VERSION, schema_digest

    return stable_hash(
        "v2-provider-dispatch",
        V2_PROVIDER_BOUNDARY_VERSION,
        # The versioned provenance is part of the identity: a request under a
        # superseded prompt/schema must never be considered equivalent to a new
        # one (otherwise a stale result would be reused and billed as current).
        PROMPT_VERSION, VISUAL_SCHEMA_VERSION, V2_REGION_READ_PROMPT_VERSION,
        # The localized coordinate contract is part of the transmitted prompt, so a
        # contract bump must invalidate a previously committed result even if the
        # region-read prompt version is unchanged.
        LOCALIZED_CONTRACT_VERSION,
        # The advertised response schema is likewise part of the transmitted
        # contract (schema alignment: the live model followed the schema). The
        # digest covers the *rendered* schema even if the version string is forgotten.
        V2_RESPONSE_SCHEMA_VERSION, schema_digest(),
        question_id, region_key, region_digest, task_kind,
        provider, model or "", str(thinking),
        reasoning_effort or "", str(max_output_tokens), source_digest,
    )


def plan_provider_dispatch(
    execution: Any,
    vision_config: Any,
    *,
    task_kind: str = "follow_up_inspection",
    evidence_digest: str | None = None,
    source_digest: str | None = None,
    region_digest: str | None = None,
    region_digests: "Mapping[str, str] | None" = None,
) -> ProviderBoundaryReport:
    """Record the dispatch-intent plan for a run's *necessary* follow-ups.

    One intent per region, regardless of how many specialists proposed a question
    about it, so equivalent provider work can never be authorized twice. Nothing
    is dispatched: every plan is ``dispatch_allowed=False`` and
    ``provider_requests`` is necessarily ``0``.

    ``source_digest`` is the **stable, source-content-scoped** identity that the
    request fingerprint is bound to (Phase 9, A2). It is required in spirit: when
    omitted, the boundary falls back to ``evidence_digest`` and finally to the
    mutable ``execution.snapshot_id`` — a *documented limitation* for a legacy
    caller, not a silent guarantee. The V2 DEV runtime always supplies the source
    digest so a crash inside the canonical-materialization window cannot change the
    request identity.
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
    digest = (
        source_digest
        or evidence_digest
        or str(getattr(execution, "snapshot_id", "") or "")
    )
    region_digest = str(region_digest or "")
    region_digests = dict(region_digests or {})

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
        rd = str(region_digests.get(region, region_digest))
        plans.append(
            ProviderDispatchPlan(
                request_fingerprint=_request_fingerprint(
                    question_id=authoritative.question_id, region_key=region,
                    region_digest=rd, task_kind=task_kind,
                    provider=provider, model=model, thinking=thinking,
                    reasoning_effort=reasoning_effort,
                    max_output_tokens=max_output_tokens, source_digest=digest,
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
                task_kind=task_kind,
                region_digest=rd,
                source_digest=digest,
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
