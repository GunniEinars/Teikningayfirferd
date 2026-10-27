"""Versioned experimental flags for the offline OCR path.

The default is OFF. Normal V1/V2 extraction, indexing, reconciliation,
detection, visual-provider analysis and reporting do not consult these flags and
do not import the OCR runtime.

Two independent opt-ins are required for the Stage 3 native/OCR fusion path:

* the Stage 1 master flag — ``Config(ocr_experimental_enabled=True)`` or
  ``BIM_OCR_EXPERIMENTAL=1``;
* the Stage 3 fusion flag — ``Config(ocr_fusion_enabled=True)`` or
  ``BIM_OCR_FUSION=1``.

The master flag alone continues to permit only the isolated Stage 1
qualification tool. Enabling both flags permits the experimental fusion path in
isolated development/qualification runs. Neither flag enables OCR in an
installed release, and neither permits a provider call.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from typing import Any

from .ocr_trust import (
    QualificationResult,
    evaluate_model_dir_override,
    evaluate_qualification,
)

OCR_FEATURE_ENV = "BIM_OCR_EXPERIMENTAL"
OCR_FUSION_ENV = "BIM_OCR_FUSION"
# A frozen production sidecar is not authorized for experimental OCR. A future
# qualification package may include this marker explicitly; the marker is not
# part of the normal source tree or a production release.
OCR_QUALIFICATION_MARKER = (
    Path(__file__).resolve().parent / "ocr_models" / "QUALIFICATION_AUTHORIZED"
)
_TRUTHY = {"1", "true", "yes", "on"}


def is_frozen_build() -> bool:
    """True for a PyInstaller/frozen application sidecar."""

    return bool(getattr(sys, "frozen", False))


_QUALIFICATION_CACHE: dict[tuple[str, bool], QualificationResult] = {}
_QUALIFICATION_LOCK = threading.Lock()


def qualification_build_status(*, refresh: bool = False) -> QualificationResult:
    """Return the validated qualification state and an explicit refusal reason.

    The marker is not trusted by filename.  Its schema, declared model identity,
    composite digest and executable binding are validated against the compiled
    approval record; the actual model bytes, licence/notice and allowlist are
    validated against the approved bundle.  The result is cached per process so
    repeated readiness checks are consistent and do not re-hash the model files
    on every request.  Use ``refresh=True`` (or the test helper) to revalidate.
    """

    frozen = is_frozen_build()
    model_dir = OCR_QUALIFICATION_MARKER.parent
    key = (str(model_dir), frozen)
    if not refresh:
        with _QUALIFICATION_LOCK:
            cached = _QUALIFICATION_CACHE.get(key)
        if cached is not None:
            return cached
    result = evaluate_qualification(
        model_dir,
        require_runtime_components=frozen,
    )
    with _QUALIFICATION_LOCK:
        _QUALIFICATION_CACHE[key] = result
    return result


def reset_qualification_cache() -> None:
    """Forget the cached result (tests and an explicit operator re-check only)."""

    with _QUALIFICATION_LOCK:
        _QUALIFICATION_CACHE.clear()


def qualification_build_authorized() -> bool:
    """Only a fully validated qualification package may run OCR frozen."""

    try:
        return qualification_build_status().authorized
    except OSError:
        return False


def resolve_ocr_model_dir(
    config: Any | None = None,
) -> tuple[Path | None, QualificationResult | None]:
    """Return the model directory that OCR may actually load.

    Source development keeps the caller-supplied directory (``Config.
    ocr_model_dir``).  A frozen/qualified build is different: the bundled
    approved directory is the only payload the compiled approval record and the
    qualification marker validated, so an explicit override may never redirect
    inference elsewhere.  The returned directory is the validated bundled
    directory itself, not the caller's alias, so the model loader consumes
    exactly the verified path (no check-then-use gap).

    Returns ``(model_dir, refusal)``.  ``refusal`` is ``None`` when the selected
    directory may be used; otherwise ``model_dir`` is ``None`` and the caller
    must record the explicit qualification limitation.
    """

    requested = getattr(config, "ocr_model_dir", None) if config is not None else None
    if not is_frozen_build():
        return (Path(requested) if requested is not None else None), None

    status = qualification_build_status()
    if not status.authorized:
        return None, status

    approved_dir = OCR_QUALIFICATION_MARKER.parent
    if requested is None:
        return approved_dir, None

    raw_requested = (
        getattr(config, "ocr_model_dir_requested", None) or requested
    )
    refusal = evaluate_model_dir_override(
        raw_requested,
        approved_dir=approved_dir,
        requested_resolved=requested,
    )
    if refusal is not None:
        return None, refusal
    return approved_dir, None


class OcrModelDirRefused(RuntimeError):
    """The requested OCR model directory is outside the qualified authority."""

    def __init__(self, result: QualificationResult) -> None:
        self.result = result
        super().__init__(f"{result.code}: {result.message}")


def _build_allows_ocr() -> bool:
    return not is_frozen_build() or qualification_build_authorized()


class OcrFeatureDisabled(RuntimeError):
    """Raised when the experimental OCR path is invoked while disabled."""


def env_flag_enabled(environ: dict[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return str(env.get(OCR_FEATURE_ENV, "")).strip().lower() in _TRUTHY


def ocr_feature_enabled(
    config: Any | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> bool:
    """Return whether the experimental OCR path is explicitly enabled.

    A frozen build fails closed unless it carries the qualification marker. This
    prevents a machine-level ``BIM_OCR_*`` variable from activating OCR in an
    installed production sidecar.
    """

    if not _build_allows_ocr():
        return False
    configured = bool(getattr(config, "ocr_experimental_enabled", False)) if config else False
    return configured or env_flag_enabled(environ)


def ocr_fusion_enabled(
    config: Any | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> bool:
    """Return whether the Stage 3 native/OCR fusion path is explicitly enabled.

    The Stage 1 master flag remains mandatory. This prevents a Stage 1
    qualification environment from silently activating indexing fusion.
    """

    if not ocr_feature_enabled(config, environ=environ):
        return False
    configured = bool(getattr(config, "ocr_fusion_enabled", False)) if config else False
    env = os.environ if environ is None else environ
    return configured or str(env.get(OCR_FUSION_ENV, "")).strip().lower() in _TRUTHY


def ocr_build_refusal(
    config: Any | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> QualificationResult | None:
    """Return the qualification refusal when OCR was requested but is blocked.

    A frozen build whose marker/model payload fails validation must not merely
    look as if OCR had never been requested.  The run still stays native-only,
    but indexing records an explicit qualification limitation and does not
    report the page as fully analyzed.  Returns ``None`` when OCR was not
    requested or when the build is authorized.
    """

    if not is_frozen_build():
        return None
    configured = bool(getattr(config, "ocr_fusion_enabled", False)) if config else False
    env = os.environ if environ is None else environ
    requested = configured or str(env.get(OCR_FUSION_ENV, "")).strip().lower() in _TRUTHY
    if not requested:
        return None
    _, refusal = resolve_ocr_model_dir(config)
    return refusal


def require_ocr_feature(
    config: Any | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> None:
    """Fail closed when the experimental OCR path has not been enabled."""

    if not ocr_feature_enabled(config, environ=environ):
        raise OcrFeatureDisabled(
            "The experimental OCR path is OFF. Set Config(ocr_experimental_enabled=True) "
            f"or {OCR_FEATURE_ENV}=1 for an isolated qualification run. "
            "Frozen production builds additionally require the explicit "
            "qualification marker; an environment variable alone cannot enable "
            "OCR in an installed release."
        )


def require_ocr_fusion(
    config: Any | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> None:
    """Fail closed when Stage 3 fusion is not explicitly enabled."""

    if not ocr_fusion_enabled(config, environ=environ):
        raise OcrFeatureDisabled(
            "The experimental OCR fusion path is OFF. It requires the Stage 1 "
            f"master flag plus Config(ocr_fusion_enabled=True) or {OCR_FUSION_ENV}=1. "
            "This does not enable OCR in an installed release."
        )
