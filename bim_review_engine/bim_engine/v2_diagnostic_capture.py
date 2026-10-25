"""V2 — narrowly-scoped pilot diagnostic capture (disabled by default).

The first live DeepSeek synthetic pilot did not retain the raw provider body, so
its ``unusable_response`` failure could only be *inferred* from the rejection
reason (see ``V2_LIVE_PILOT_REPORT.md`` §4, limitation). This module adds a
bounded, opt-in diagnostic capture for a *future, separately authorized synthetic
pilot only*, so a schema/parser failure can be diagnosed from the actual response.

Guarantees (all fail-closed)

* **Disabled by default.** :func:`diagnostic_capture_from_env` returns ``None``
  unless ``BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR`` is explicitly set. Nothing is
  captured by an ordinary run.
* **Synthetic-only.** The capture directory must resolve *inside* an authorized
  synthetic root (``BIM_V2_SYNTHETIC_ROOTS``) and must not be, or contain, an
  installed/portable production data root. An unauthorized directory raises
  :class:`V2DiagnosticError` before anything is written.
* **Credential-scrubbing.** Records are built by the existing
  :func:`~bim_engine.raw_response_store.build_record`, which stores only hashes of
  the prompts/images and scrubs all free text through
  :func:`~bim_engine.redaction.redact_text`. Redaction is *best-effort*: it removes
  the values of the known secret environment variables (including
  ``DEEPSEEK_API_KEY``), ``Bearer``/``sk-…`` token shapes and common auth-header /
  ``api_key=`` shapes. A credential whose value is held under an unknown name and
  whose shape is not recognised cannot be detected by value; that residual is why a
  diagnostic document must be treated as sensitive and must never be published. No
  ``Authorization`` header is stored (a
  :class:`~bim_engine.vision.VisionResponse` does not carry one), and the
  provider-controlled ``usage.raw`` object is deliberately not retained.
* **Separate from canonical evidence.** A capture writes one JSON document in the
  pilot directory and never touches the durable ledger, the canonical evidence
  model or any committed provider result: it is a diagnostic side channel, not
  evidence. A capture failure is reported, never silently converted into success.

The capture is *not* a sandbox; it only ensures the artifacts this path writes are
synthetic, credential-free and separate from evidence.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .raw_response_store import RawResponseRecord, build_record
from .v2_dev_runtime import (
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    authorize_synthetic_data_dir,
)
from .vision import VisionRequest, VisionResponse

#: The explicit opt-in for pilot diagnostic capture. Unset by default, so the
#: capture is disabled outside an approved pilot.
ENV_V2_PILOT_DIAGNOSTIC_DIR = "BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR"
#: The single diagnostic document written inside the pilot directory.
DIAGNOSTIC_FILENAME = "provider_diagnostics.json"
DIAGNOSTIC_DOCUMENT_TYPE = "teikningayfirferd.v2_pilot_diagnostic_capture"
DIAGNOSTIC_VERSION = "1.0.0"


class V2DiagnosticError(RuntimeError):
    """Raised when a diagnostic capture would be written unsafely."""


@dataclass
class PilotDiagnosticCapture:
    """A bounded, credential-free recorder for one authorized synthetic pilot.

    Records every provider request/response pair it is shown and can write them to
    a single JSON document inside the pilot directory. It is independent of
    canonical evidence and of the durable ledger.
    """

    directory: Path
    records: list[RawResponseRecord] = field(default_factory=list)
    #: Serialises appends when several dispatch workers capture concurrently.
    #: The document itself is written once, after the pass, on the caller thread.
    _lock: threading.Lock = field(
        default_factory=threading.Lock, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        self.directory = Path(self.directory)

    @property
    def count(self) -> int:
        return len(self.records)

    def record(
        self, request: VisionRequest, response: VisionResponse
    ) -> RawResponseRecord:
        """Retain the redacted request/response pair (never a credential)."""
        rec = build_record(request, response)
        with self._lock:
            self.records.append(rec)
        return rec

    def to_document(self) -> dict[str, Any]:
        return {
            "type": DIAGNOSTIC_DOCUMENT_TYPE,
            "version": DIAGNOSTIC_VERSION,
            "synthetic_only": True,
            "credential_redaction": (
                "best-effort: known secret env values + token/header shapes; "
                "treat as sensitive and never publish"
            ),
            "note": (
                "Diagnostic capture for an authorized synthetic-only pilot. Free "
                "text is redacted (best-effort); prompts/images are stored as hashes "
                "only; the provider-controlled usage.raw object is not retained and "
                "no Authorization header is stored. This document is diagnostic, not "
                "canonical evidence, and must not be published to GitHub."
            ),
            "record_count": len(self.records),
            "records": [r.to_dict() for r in self.records],
        }

    def save(self, *, path: str | Path | None = None) -> Path:
        """Write the diagnostic document inside this capture's directory (atomic).

        The write is confined to the capture's own (factory-authorized synthetic)
        directory: a caller-supplied ``path`` that resolves outside it is refused, so
        confinement is a property of the class and not merely of the factory.
        """
        root = self.directory.resolve()
        target = (
            Path(path) if path is not None else root / DIAGNOSTIC_FILENAME
        ).resolve()
        if target != root and root not in target.parents:
            raise V2DiagnosticError(
                f"refusing to write pilot diagnostics outside the capture directory "
                f"{root}: {target}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self.to_document(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(target)
        return target


def authorize_diagnostic_dir(
    directory: Any, env: Mapping[str, str] | None = None
) -> Path:
    """Return the resolved diagnostic directory only if it is synthetic.

    Fails closed: the directory must be inside an explicitly authorized synthetic
    root and must not be, or contain, a known installed/portable production data
    root. Reuses the DEV runtime's existing confinement so there is one definition
    of "an authorized synthetic directory".
    """
    try:
        return authorize_synthetic_data_dir(directory, env)
    except V2DevError as exc:
        raise V2DiagnosticError(
            "refusing to write pilot diagnostics outside an authorized synthetic "
            f"root: {exc}"
        ) from exc


def diagnostic_capture_from_env(
    env: Mapping[str, str] | None = None,
) -> PilotDiagnosticCapture | None:
    """Build the capture from the environment, or ``None`` when disabled.

    Disabled unless ``BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR`` is set to a path inside an
    authorized synthetic root. A set-but-unauthorized directory raises
    :class:`V2DiagnosticError` (fail closed): a declared capture must never be
    silently skipped.
    """
    source = os.environ if env is None else env
    raw = str(source.get(ENV_V2_PILOT_DIAGNOSTIC_DIR, "") or "").strip().strip('"')
    if not raw:
        return None
    if not source.get(ENV_V2_SYNTHETIC_ROOTS):
        raise V2DiagnosticError(
            "pilot diagnostic capture was requested but no authorized synthetic "
            f"root is configured ({ENV_V2_SYNTHETIC_ROOTS}); refusing"
        )
    resolved = authorize_diagnostic_dir(raw, env)
    return PilotDiagnosticCapture(directory=resolved)


__all__ = [
    "ENV_V2_PILOT_DIAGNOSTIC_DIR",
    "DIAGNOSTIC_FILENAME",
    "DIAGNOSTIC_DOCUMENT_TYPE",
    "DIAGNOSTIC_VERSION",
    "V2DiagnosticError",
    "PilotDiagnosticCapture",
    "authorize_diagnostic_dir",
    "diagnostic_capture_from_env",
]
