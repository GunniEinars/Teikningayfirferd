"""V2 — gated live-provider adapter for the first synthetic DeepSeek pilot.

This module is the **only** sanctioned path by which the V2 runtime may reach the
established live provider infrastructure. It deliberately adds no second provider
stack: it builds the *existing* :class:`~bim_engine.vision.DeepSeekVisionProvider`
through the *existing* :func:`~bim_engine.vision.build_provider`, reuses the
existing :class:`~bim_engine.vision.VisionConfig` (which reads the DeepSeek
credential from ``DEEPSEEK_API_KEY`` in the process environment, injected by the
installed shell's Windows-credential mechanism), and dispatches through the
existing Phase 6 provider boundary.

The default refusal of unapproved live execution is preserved. A declared live
provider is admitted **only** when *all* of the following hold:

1. the DEV runtime gate is set (``BIM_V2_DEV=1``) — inherited from
   :mod:`bim_engine.v2_dev_runtime`;
2. the target directory is an explicitly authorized synthetic root
   (``BIM_V2_SYNTHETIC_ROOTS``) and is not an installed/portable production root;
3. an explicit live-pilot authorization is present
   (``BIM_V2_LIVE_PILOT=1``) *and* it carries an audit id, a positive request
   ceiling and the **exact content fingerprint** of the collection to be read;
4. the authorization's content fingerprint matches the run's actual pinned
   evidence (``v2_dev_runtime.pilot_content_fingerprint``), so a stale or
   mismatched authorization can never read changed content.

An environment variable or a Python method alone therefore never admits a live
provider: permission is narrow (one bounded, content-bound synthetic pilot),
explicit, and auditable (the pilot id and content fingerprint are recorded).

The **inspection regime** is part of the authorization. By default the pilot runs
the shipped whole-page overview. When the operator additionally declares
``BIM_V2_LIVE_PILOT_LOCALIZED=1`` the same authorization enables overview->localized
escalation: a necessary region whose authoritative question is a low-trust
observation with a known source coordinate is rendered as a genuine bounded crop
(the accepted Phase 9 ``region`` regime) so the shipped validator can trust a small
label it would quarantine from an overview. Enabling it is explicit, bounded,
content-bound and default-off; it never relaxes the evidence ladder.

Honest boundary (stated, not hidden): this module is not a sandbox — a hostile
in-process caller could still perform its own I/O. Its guarantee is that *this*
path refuses every live call without a valid, content-bound, bounded
authorization, and that the credential is never printed, exported, copied or
re-stored. Provider-side exactly-once execution is not claimed (see
``v2_dev_runtime``); durable result commitment remains exactly-once.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from typing import Any, Mapping

from .constants import PROVIDER_DEEPSEEK
from .deepseek import (
    DEEPSEEK_API_KEY_ENV,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from .v2_dev_runtime import (
    dev_enabled,
    pilot_content_fingerprint,
    run_v2_dev_analysis,
)
from .v2_durable import V2DurableRun
from .vision import VisionConfig, build_provider

V2_LIVE_PILOT_VERSION = "1.0.0"

#: The explicit opt-in for the bounded live pilot. Deliberately distinct from
#: ``BIM_V2_DEV`` so enabling the DEV runtime never by itself authorizes a live
#: call.
ENV_V2_LIVE_PILOT = "BIM_V2_LIVE_PILOT"
#: An audit identifier for the authorized pilot (recorded, never a secret).
ENV_V2_PILOT_ID = "BIM_V2_LIVE_PILOT_ID"
#: The exact content fingerprint the authorization is bound to. A mismatch fails
#: closed *before* anything is rendered or transmitted.
ENV_V2_PILOT_CONTENT = "BIM_V2_LIVE_PILOT_CONTENT"
#: The maximum external requests authorized for this bounded experiment.
ENV_V2_PILOT_MAX_REQUESTS = "BIM_V2_LIVE_PILOT_MAX_REQUESTS"
#: Whether the authorized pilot may escalate a justified low-trust overview read to
#: a genuine bounded localized crop (the accepted Phase 9 ``region`` regime). Off by
#: default: normal V1/V2 behaviour is a whole-page overview, and localized
#: escalation is only ever reached under an explicit, content-bound authorization.
ENV_V2_PILOT_LOCALIZED = "BIM_V2_LIVE_PILOT_LOCALIZED"

#: The initial pilot's provider/reasoning defaults. The model id is the actual
#: API model identifier the engine already sends for the shipped provider.
DEFAULT_PILOT_MODEL = DEEPSEEK_MODEL_ID
DEFAULT_PILOT_TIMEOUT_S = 120.0
DEFAULT_PILOT_MAX_OUTPUT_TOKENS = 4096

_TRUTHY = {"1", "true", "yes", "on"}


class V2LivePilotError(RuntimeError):
    """Raised when a live pilot would be run without a valid authorization."""


@dataclass(frozen=True)
class LivePilotAuthorization:
    """A narrow, explicit, auditable permission for one bounded synthetic pilot.

    It is *not* a general live-execution switch: it names the pilot, the exact
    content it may read and the maximum number of external requests it may make,
    and the provider integration only accepts it for a matching live provider.
    """

    pilot_id: str
    content_fingerprint: str
    max_requests: int
    provider_kind: str = PROVIDER_DEEPSEEK
    #: Whether this authorization permits overview->localized escalation (the
    #: accepted Phase 9 localized ``region`` regime). Default ``False`` keeps the
    #: shipped whole-page-overview behaviour; the pilot path enables it only when the
    #: operator declares it (``BIM_V2_LIVE_PILOT_LOCALIZED``). It never weakens the
    #: evidence ladder: a crop is trusted only when it is genuinely localized,
    #: source-bound and coordinate-contained.
    localized_escalation: bool = False

    def permits_provider(self, provider: Any) -> bool:
        """Whether this authorization covers the passed live provider."""
        return bool(
            getattr(provider, "is_live", False)
            and getattr(provider, "kind", None) == self.provider_kind
        )

    def permits_content(self, fingerprint: str) -> bool:
        """Whether the authorization is bound to the passed content fingerprint."""
        return bool(fingerprint) and fingerprint == self.content_fingerprint

    def to_dict(self) -> dict:
        return {
            "pilot_id": self.pilot_id,
            "content_fingerprint": self.content_fingerprint,
            "max_requests": self.max_requests,
            "provider_kind": self.provider_kind,
            "localized_escalation": self.localized_escalation,
        }


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in _TRUTHY


def live_pilot_authorization(
    env: Mapping[str, str] | None = None,
) -> LivePilotAuthorization | None:
    """Parse the live-pilot authorization from the environment.

    Returns ``None`` when no pilot is declared. A *declared* pilot with an
    incomplete or invalid authorization raises
    :class:`V2LivePilotError` (fail closed): declaring the pilot is a request to
    run it, so an incomplete declaration must never be silently treated as
    "disabled".
    """
    source = os.environ if env is None else env
    if not _truthy(source.get(ENV_V2_LIVE_PILOT)):
        return None
    pilot_id = str(source.get(ENV_V2_PILOT_ID, "") or "").strip()
    content = str(source.get(ENV_V2_PILOT_CONTENT, "") or "").strip()
    max_raw = str(source.get(ENV_V2_PILOT_MAX_REQUESTS, "") or "").strip()
    problems: list[str] = []
    if not pilot_id:
        problems.append(ENV_V2_PILOT_ID)
    if not content:
        problems.append(ENV_V2_PILOT_CONTENT)
    max_requests = 0
    try:
        max_requests = int(max_raw)
    except (TypeError, ValueError):
        problems.append(ENV_V2_PILOT_MAX_REQUESTS)
    if max_requests <= 0:
        if ENV_V2_PILOT_MAX_REQUESTS not in problems:
            problems.append(ENV_V2_PILOT_MAX_REQUESTS)
    if problems:
        raise V2LivePilotError(
            "a live pilot was declared but the authorization is incomplete; "
            f"missing/invalid: {', '.join(sorted(set(problems)))}"
        )
    return LivePilotAuthorization(
        pilot_id=pilot_id,
        content_fingerprint=content,
        max_requests=max_requests,
        localized_escalation=_truthy(source.get(ENV_V2_PILOT_LOCALIZED)),
    )


def authorize_live_pilot(
    snapshot: Any, env: Mapping[str, str] | None = None
) -> LivePilotAuthorization:
    """Validate the declared authorization against the run's actual content.

    Fails closed: the DEV gate must be on, an authorization must be declared, and
    its ``content_fingerprint`` must equal this collection's
    :func:`~bim_engine.v2_dev_runtime.pilot_content_fingerprint`. No credential and
    no drawing content is read here.
    """
    if not dev_enabled(env):
        raise V2LivePilotError(
            "the live pilot requires the V2 development gate; refusing"
        )
    authorization = live_pilot_authorization(env)
    if authorization is None:
        raise V2LivePilotError(
            "no live-pilot authorization is declared; refusing to make an external "
            "request"
        )
    fingerprint = pilot_content_fingerprint(snapshot)
    if not authorization.permits_content(fingerprint):
        raise V2LivePilotError(
            f"the live-pilot authorization for {authorization.pilot_id!r} is not bound "
            "to this collection's content fingerprint; refusing to read changed "
            "content under a stale authorization"
        )
    return authorization


@dataclass(frozen=True)
class LivePilotSession:
    """A ready-to-use live pilot session (provider + its versioned config)."""

    provider: Any
    vision_config: VisionConfig
    authorization: LivePilotAuthorization

    @property
    def model(self) -> str:
        return str(self.vision_config.model or "")


def build_deepseek_provider(
    authorization: LivePilotAuthorization,
    *,
    env: Mapping[str, str] | None = None,
    timeout_s: float = DEFAULT_PILOT_TIMEOUT_S,
    max_output_tokens: int = DEFAULT_PILOT_MAX_OUTPUT_TOKENS,
    thinking: bool = False,
    reasoning_effort: str | None = None,
) -> LivePilotSession:
    """Build the shipped DeepSeek provider for the authorized pilot.

    Reuses :func:`~bim_engine.vision.build_provider`. The credential is read at
    call time from ``DEEPSEEK_API_KEY`` in the **process environment** (exactly how
    the installed shell injects it); this function never prints, exports, copies or
    re-stores it, and fails closed if it is absent. ``env`` is only a presence
    pre-check (and a test seam).

    ``thinking`` defaults to ``False`` for the pilot: the necessary reads are
    bounded whole-page/tile perceptions, and disabling reasoning avoids the
    truncation class the audits identified. It is recorded in provenance either
    way.

    ``max_retries=0`` is set deliberately so the pilot's authorized request ceiling
    counts *exactly* the external attempts made (a provider-internal retry would
    otherwise multiply HTTP requests beyond the recorded ``analyze`` count).
    """
    source = os.environ if env is None else env
    key = source.get(DEEPSEEK_API_KEY_ENV)
    if not key:
        raise V2LivePilotError(
            "no DeepSeek credential is configured for the live pilot "
            f"({DEEPSEEK_API_KEY_ENV} is unset); refusing"
        )
    config = VisionConfig(
        provider=PROVIDER_DEEPSEEK,
        model=DEFAULT_PILOT_MODEL,
        authorized=True,
        collection_authorized=True,
        json_mode=True,
        thinking=thinking,
        reasoning_effort=reasoning_effort,
        max_output_tokens=int(max_output_tokens),
        timeout_s=float(timeout_s),
        max_retries=0,
    )
    provider = build_provider(config)
    if not getattr(provider, "is_live", False):
        raise V2LivePilotError(
            "the constructed provider is not live; refusing to treat it as the "
            "authorized DeepSeek pilot provider"
        )
    if not authorization.permits_provider(provider):
        raise V2LivePilotError(
            "the constructed provider does not match the live-pilot authorization"
        )
    return LivePilotSession(
        provider=provider, vision_config=config, authorization=authorization
    )


def run_live_pilot(
    db: Any,
    config: Any,
    run_id: str,
    *,
    authorization: LivePilotAuthorization,
    session: LivePilotSession | None = None,
    env: Mapping[str, str] | None = None,
    max_workers: int = 1,
    cancel_event: Any = None,
    render: bool = True,
    diagnostic_capture: Any = None,
) -> Any:
    """Run one bounded, authorized live pilot pass and return the honest report.

    Requires an explicit :class:`LivePilotAuthorization`; it is verified again
    against the run's actual content inside
    :func:`~bim_engine.v2_dev_runtime.run_v2_dev_analysis`. A live provider is
    built only when no ``session`` is supplied. Provider dispatch is sequential
    (one active dispatcher), so the bounded request ceiling is enforced without
    concurrency ambiguity.
    """
    if authorization is None:
        raise V2LivePilotError("run_live_pilot requires an explicit authorization")
    if session is None:
        session = build_deepseek_provider(authorization, env=env)
    # Keep the authorized request ceiling *experiment-wide*, not per invocation:
    # subtract the cumulative external provider requests this run has already made.
    # Repeated invocations therefore cannot multiply the external requests beyond
    # the single authorized maximum (a fully-committed repeat needs 0 anyway), even
    # when earlier attempts failed and had to be retried.
    durable = V2DurableRun(db, run_id)
    # Experiment-wide (Phase 9 Gate-0 E): a NEW run id must not reset the
    # authorized ceiling, so the cumulative count spans the whole pilot database.
    already = durable.provider_request_count_experiment_wide()
    remaining = max(0, int(authorization.max_requests) - already)
    effective = (
        replace(authorization, max_requests=remaining)
        if remaining != authorization.max_requests
        else authorization
    )
    return run_v2_dev_analysis(
        db,
        config,
        run_id,
        provider=session.provider,
        live_authorization=effective,
        dispatch_vision_config=session.vision_config,
        max_workers=max(1, int(max_workers)),
        cancel_event=cancel_event,
        env=env,
        render=render,
        diagnostic_capture=diagnostic_capture,
        # The declared inspection regime travels with the authorization: the
        # sanctioned live path executes exactly what the operator authorized. Off by
        # default, so an un-declared pilot runs the shipped whole-page overview.
        localized_escalation=bool(effective.localized_escalation),
    )


__all__ = [
    "V2_LIVE_PILOT_VERSION",
    "ENV_V2_LIVE_PILOT",
    "ENV_V2_PILOT_ID",
    "ENV_V2_PILOT_CONTENT",
    "ENV_V2_PILOT_MAX_REQUESTS",
    "ENV_V2_PILOT_LOCALIZED",
    "DEFAULT_PILOT_MODEL",
    "DEFAULT_PILOT_TIMEOUT_S",
    "DEFAULT_PILOT_MAX_OUTPUT_TOKENS",
    "V2LivePilotError",
    "LivePilotAuthorization",
    "LivePilotSession",
    "live_pilot_authorization",
    "authorize_live_pilot",
    "build_deepseek_provider",
    "run_live_pilot",
]
