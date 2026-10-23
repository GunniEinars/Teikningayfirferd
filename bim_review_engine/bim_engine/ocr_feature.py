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
from pathlib import Path
from typing import Any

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


def qualification_build_authorized() -> bool:
    """Only an explicitly marked qualification package may run OCR frozen."""

    try:
        return OCR_QUALIFICATION_MARKER.is_file()
    except OSError:
        return False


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
