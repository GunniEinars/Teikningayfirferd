"""Content-bound operator consent for a **live** V2 engineering analysis.

The V2 engineering analysis mode (``v2_analysis_mode.ANALYSIS_MODE_V2_ENGINEERING``)
is reachable through the normal desktop workflow
(``start_analysis`` -> Rust job runner -> ``bim_bridge.py pipeline --step visual
--analysis-mode v2_engineering``). Without this authorization that route performs
only the deterministic/native synthesis (or, in a development process, consumes a
DEV-only offline fixture); it never builds a *real* provider.

This module owns the one missing production concept: an explicit, **content-bound
operator authorization** that lets the *same* route use the existing live DeepSeek
provider integration (:mod:`bim_engine.vision` / :mod:`bim_engine.deepseek`) for a
selected project. It deliberately adds no second provider stack, no second
scheduler and no second results store: it produces a duck-typed authorization the
*existing* provider boundary already understands, and it is verified against the
run's exact source identities before any region is rendered or transmitted.

Design constraints (production cost policy — quality first):

* **No arbitrary project spending cap.** ``max_requests`` is ``None`` by default,
  meaning "run to the natural end": the analysis stops only when the finite work
  queue is complete. An explicit positive integer *ceiling* may still be supplied
  for a bounded experiment (the Gate B pilot), but it is never required.
* **Technical reliability safeguards are retained regardless.** The provider
  boundary keeps the finite per-content attempt budget, request/content
  deduplication, controlled concurrency and the durable exactly-once result
  commitment; only the artificial money/request cap is removed.

The authorization binds to the **actual source bytes**: it declares the set of
source-file SHA-256 identities the operator approved and is refused unless the
run's pinned page-source fingerprints are exactly that set. A changed, added or
removed source file therefore invalidates the consent rather than silently
transmitting changed content. An available API key is never implied consent.

Honest boundary (stated, not hidden): this module is not a sandbox. Its guarantee
is that *this* path refuses every live call without a valid, content-bound
authorization, and that the credential is never printed, exported, copied or
re-stored.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .constants import PROVIDER_DEEPSEEK
from .deepseek import (
    DEEPSEEK_API_KEY_ENV,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_MODEL_VERSION,
)
from .v2_dev_runtime import (
    V2DevError,
    _is_within,
    pilot_content_fingerprint,
    require_runtime,
)
from .vision import VisionConfig, build_provider

#: The consent-document version (the shape/semantics below).
V2_LIVE_CONSENT_VERSION = "1.0.0"
#: A short, stable tag guarding against a wrong JSON document.
V2_LIVE_CONSENT_KIND = "v2_live_analysis_consent"
#: The process-scoped environment variable carrying the consent JSON document.
#: Set only by the desktop shell (server-side, never from frontend text) when the
#: operator has explicitly authorized external processing for the project.
ENV_V2_LIVE_CONSENT = "BIM_V2_LIVE_CONSENT"

#: The shipped live V2 model/reasoning defaults (identical to the accepted Gate B
#: pilot so the integrated route exercises the same provider contract).
DEFAULT_LIVE_MODEL = DEEPSEEK_MODEL_ID
DEFAULT_LIVE_MODEL_VERSION = DEEPSEEK_MODEL_VERSION
#: ``None`` means "auto": the per-task budgets in ``constants.OUTPUT_TOKENS_BY_TASK``
#: (with reasoning headroom) are used. A fixed 4096 previously overrode those
#: budgets and truncated dense-sheet JSON on ``finish_reason=length``.
DEFAULT_LIVE_MAX_OUTPUT_TOKENS: int | None = None
DEFAULT_LIVE_TIMEOUT_S = 120.0

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class V2LiveConsentError(V2DevError):
    """Raised when a live-consent document is absent, malformed or unbound."""


@dataclass(frozen=True)
class V2LiveScope:
    """The transmission scope the operator approved for one live V2 analysis.

    ``overview`` permits whole-page overview images; ``localized_crops`` permits
    bounded high-resolution crop reads; ``crop_expansion`` permits the bounded
    automatic context expansion a localized crop performs inside the approved
    pages. A crop read without the expansion permission is refused (the expansion
    is intrinsic to a localized read, not optional).
    """

    overview: bool = True
    localized_crops: bool = True
    crop_expansion: bool = True

    def to_dict(self) -> dict[str, bool]:
        return {
            "overview": bool(self.overview),
            "localized_crops": bool(self.localized_crops),
            "crop_expansion": bool(self.crop_expansion),
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "V2LiveScope":
        if not isinstance(raw, Mapping):
            raise V2LiveConsentError(
                "live consent 'scope' must be an object with boolean "
                "'overview'/'localized_crops'/'crop_expansion' flags"
            )
        flags: dict[str, bool] = {}
        for key in ("overview", "localized_crops", "crop_expansion"):
            value = raw.get(key)
            if not isinstance(value, bool):
                raise V2LiveConsentError(
                    f"live consent scope flag {key!r} must be a boolean"
                )
            flags[key] = value
        scope = cls(**flags)
        if not (scope.overview or scope.localized_crops):
            raise V2LiveConsentError(
                "live consent must permit at least one read regime "
                "(whole-page overview or localized crops)"
            )
        if scope.localized_crops and not scope.crop_expansion:
            raise V2LiveConsentError(
                "a localized crop read implicitly performs bounded context "
                "expansion within the approved pages; 'crop_expansion' must be "
                "granted when 'localized_crops' is"
            )
        return scope


@dataclass(frozen=True)
class V2LiveConsent:
    """A validated, explicit, content-bound authorization for one live V2 run.

    It implements the *same* duck-typed contract the provider boundary already
    enforces for :class:`bim_engine.v2_live_pilot.LivePilotAuthorization`
    (``permits_provider`` / ``permits_content`` / ``localized_escalation`` /
    ``max_requests``), plus a source-set binding (``permits_sources``) the runtime
    can verify directly against the run's pinned page-source fingerprints.
    """

    authorization_id: str
    source_sha256: frozenset[str]
    scope: V2LiveScope
    max_requests: int | None = None
    provider: str = PROVIDER_DEEPSEEK
    model: str = DEFAULT_LIVE_MODEL
    authorized_at: str = ""
    #: The exact engine data directory this authorization binds (the DEV
    #: real-project trial root). Empty when the authorization only permits a
    #: synthetic root (the previous behaviour). The runtime independently refuses
    #: this root if it is a protected release/portable production root.
    data_root: str = ""

    # -- regime / provider ---------------------------------------------------
    @property
    def localized_escalation(self) -> bool:
        """Whether this authorization permits (and requires) localized crops.

        When whole-page overview reads are not permitted, the pass is forced into
        the localized regime so it never renders an unapproved overview.
        """
        return bool(self.scope.localized_crops or not self.scope.overview)

    def permits_provider(self, provider: Any) -> bool:
        return bool(
            getattr(provider, "is_live", False)
            and getattr(provider, "kind", None) == self.provider
        )

    def permits_content(self, fingerprint: str) -> bool:
        """Whether a ``pilot_content_fingerprint`` is bound to this consent.

        The desktop shell cannot compute the engine's internal content
        fingerprint, so the durable binding is the source-set check
        (:meth:`permits_sources`); this method is provided so the shared runtime
        guard can treat both authorization shapes uniformly. It never returns
        ``True`` from a hash it did not itself derive, so it cannot be spoofed by
        a caller.
        """
        return False

    def permits_sources(self, source_sha256: frozenset[str]) -> bool:
        """Whether the run's exact source-file identities are the approved set."""
        return bool(source_sha256) and frozenset(source_sha256) == self.source_sha256

    def permits_data_dir(self, path: Any) -> bool:
        """Whether ``path`` is the data directory this authorization binds.

        Empty (unbound) always returns ``False`` so a legacy/synthetic-only
        authorization can never admit a real (non-synthetic) data root. The
        runtime additionally refuses a bound root that is a protected
        release/portable production root.
        """
        if not self.data_root:
            return False
        try:
            return _is_within(Path(path).resolve(), Path(self.data_root).resolve())
        except OSError:  # pragma: no cover - defensive
            return False

    # -- serialization -------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "authorization_id": self.authorization_id,
            "provider": self.provider,
            "model": self.model,
            "source_sha256": sorted(self.source_sha256),
            "scope": self.scope.to_dict(),
            "max_requests": self.max_requests,
            "authorized_at": self.authorized_at,
            "data_root": self.data_root,
        }

    def to_provenance(self, *, content_fingerprint: str = "") -> dict[str, Any]:
        """A bounded, non-confidential provenance record for the run event.

        It records the authorization identity, the provider/model, the approved
        regimes, the derived content fingerprint and whether a DEV trial data root
        was bound — never the raw source or image payloads and never the local
        path itself.
        """
        return {
            "kind": "live_consent",
            "authorization_id": self.authorization_id,
            "provider": self.provider,
            "model": self.model,
            "scope": self.scope.to_dict(),
            "request_ceiling": self.max_requests,
            "source_identity_count": len(self.source_sha256),
            "trial_data_root": bool(self.data_root),
            "content_fingerprint": content_fingerprint,
        }


def load_live_consent(env: Mapping[str, str] | None = None) -> V2LiveConsent | None:
    """Parse and validate the live consent from the process environment.

    Returns ``None`` when no consent is declared (the ordinary offline/DEV path,
    which dispatches nothing). A *declared* but malformed or incomplete consent
    raises :class:`V2LiveConsentError` (fail closed): declaring a live run is a
    request to run it, so an incomplete declaration must never be silently
    treated as "disabled", and it must never fall back to the offline fixture.
    """
    require_runtime(env)
    source = os.environ if env is None else env
    raw = str(source.get(ENV_V2_LIVE_CONSENT, "") or "").strip()
    if not raw:
        return None
    try:
        document = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise V2LiveConsentError(
            f"live consent ({ENV_V2_LIVE_CONSENT}) is not valid JSON: {exc}"
        ) from exc
    if not isinstance(document, Mapping):
        raise V2LiveConsentError("live consent must be a JSON object")

    version = str(document.get("consent_version") or "")
    if version != V2_LIVE_CONSENT_VERSION:
        raise V2LiveConsentError(
            f"unsupported live consent_version {version!r}; expected "
            f"{V2_LIVE_CONSENT_VERSION!r}"
        )
    kind = str(document.get("kind") or "")
    if kind != V2_LIVE_CONSENT_KIND:
        raise V2LiveConsentError(
            f"unsupported live consent kind {kind!r}; expected {V2_LIVE_CONSENT_KIND!r}"
        )

    authorization_id = str(document.get("authorization_id") or "").strip()
    if not authorization_id:
        raise V2LiveConsentError("live consent requires a non-empty authorization_id")

    provider = str(document.get("provider") or "").strip().lower()
    if provider != PROVIDER_DEEPSEEK:
        raise V2LiveConsentError(
            f"live consent declares an unsupported provider {provider!r}; only "
            f"{PROVIDER_DEEPSEEK!r} is available"
        )
    model = str(document.get("model") or "").strip() or DEFAULT_LIVE_MODEL
    if model not in (DEEPSEEK_MODEL_ID, DEEPSEEK_MODEL_VERSION):
        raise V2LiveConsentError(
            f"live consent declares an unsupported model {model!r}; only "
            f"{DEEPSEEK_MODEL_ID!r} is available"
        )

    raw_sources = document.get("source_sha256")
    if (
        not isinstance(raw_sources, list)
        or not raw_sources
        or not all(isinstance(s, str) and _SHA256_RE.match(s.lower()) for s in raw_sources)
    ):
        raise V2LiveConsentError(
            "live consent 'source_sha256' must be a non-empty list of lowercase "
            "sha256 source-file identities"
        )
    source_sha256 = frozenset(s.lower() for s in raw_sources)

    scope = V2LiveScope.from_dict(document.get("scope"))

    # The optional DEV trial data root this authorization binds. Absent/empty
    # means the authorization permits only a synthetic root (the previous
    # behaviour). A present value must be an absolute path.
    raw_root = document.get("data_root")
    if raw_root is None or (isinstance(raw_root, str) and not raw_root.strip()):
        data_root = ""
    elif not isinstance(raw_root, str) or not os.path.isabs(raw_root.strip()):
        raise V2LiveConsentError(
            "live consent 'data_root' must be an absolute path or null"
        )
    else:
        data_root = os.path.normpath(raw_root.strip())

    raw_max = document.get("max_requests")
    max_requests: int | None
    if raw_max is None:
        # The default: run to the natural end. Not an arbitrary cap.
        max_requests = None
    elif isinstance(raw_max, bool) or not isinstance(raw_max, int) or raw_max <= 0:
        raise V2LiveConsentError(
            "live consent 'max_requests' must be null (no arbitrary cap) or a "
            "positive integer ceiling"
        )
    else:
        max_requests = int(raw_max)

    return V2LiveConsent(
        authorization_id=authorization_id,
        source_sha256=source_sha256,
        scope=scope,
        max_requests=max_requests,
        provider=provider,
        model=model,
        authorized_at=str(document.get("authorized_at") or ""),
        data_root=data_root,
    )


@dataclass(frozen=True)
class V2LiveSession:
    """A ready-to-use live V2 provider session (provider + its versioned config)."""

    provider: Any
    vision_config: VisionConfig
    consent: V2LiveConsent


def build_live_provider(
    consent: V2LiveConsent,
    *,
    env: Mapping[str, str] | None = None,
    timeout_s: float = DEFAULT_LIVE_TIMEOUT_S,
    max_output_tokens: int | None = DEFAULT_LIVE_MAX_OUTPUT_TOKENS,
) -> V2LiveSession:
    """Build the shipped DeepSeek provider for an authorized live V2 run.

    Reuses :func:`bim_engine.vision.build_provider`. The credential is read at call
    time from ``DEEPSEEK_API_KEY`` in the **process environment** (exactly how the
    installed shell injects it); this function never prints, copies or re-stores
    it, and fails closed if it is absent. ``max_retries=0`` keeps the authorized
    request accounting exact (the boundary counts external attempts; a
    provider-internal retry would multiply HTTP requests beyond that count).
    """
    source = os.environ if env is None else env
    if not str(source.get(DEEPSEEK_API_KEY_ENV, "") or "").strip():
        raise V2LiveConsentError(
            "no DeepSeek credential is configured for the authorized live V2 "
            f"analysis ({DEEPSEEK_API_KEY_ENV} is unset); refusing"
        )
    config = VisionConfig(
        provider=PROVIDER_DEEPSEEK,
        model=DEFAULT_LIVE_MODEL,
        authorized=True,
        collection_authorized=True,
        json_mode=True,
        thinking=False,
        max_output_tokens=(
            int(max_output_tokens) if max_output_tokens is not None else None
        ),
        timeout_s=float(timeout_s),
        max_retries=0,
    )
    provider = build_provider(config)
    if not consent.permits_provider(provider):
        raise V2LiveConsentError(
            "the constructed provider does not match the live consent"
        )
    return V2LiveSession(provider=provider, vision_config=config, consent=consent)


__all__ = [
    "V2_LIVE_CONSENT_VERSION",
    "V2_LIVE_CONSENT_KIND",
    "ENV_V2_LIVE_CONSENT",
    "DEFAULT_LIVE_MODEL",
    "DEFAULT_LIVE_MODEL_VERSION",
    "DEFAULT_LIVE_MAX_OUTPUT_TOKENS",
    "DEFAULT_LIVE_TIMEOUT_S",
    "V2LiveConsentError",
    "V2LiveScope",
    "V2LiveConsent",
    "V2LiveSession",
    "load_live_consent",
    "build_live_provider",
    "pilot_content_fingerprint",
]
