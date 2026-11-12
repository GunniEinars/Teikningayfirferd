"""Canonical offline full-review configuration and OCR readiness (Core 2).

This module is the single explicit contract between the desktop bridge and the
already-built analysis engine for a *full offline engineering review*:

* native-first extraction/indexing is unchanged;
* the accepted deterministic V1 native/OCR-assisted comparison is enabled;
* the local OCR fusion path is enabled through typed configuration (never an
  inherited environment variable);
* the accepted Stage 4B/4C V2 engineering path runs unchanged and remains
  native-equivalent (its ``include_ocr`` is still false);
* no provider is selected or implied by any helper here.

A frozen/installed build remains fail-closed: :func:`ocr_status` reports the
build gate honestly and the OCR engine itself re-enforces it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

FULL_OFFLINE_REVIEW_VERSION = "1.0.0"
FULL_OFFLINE_REVIEW_PROFILE = "offline_full_review"


def build_full_review_config(
    data_dir: str | Path,
    *,
    source_root: str | Path | None = None,
    ocr_enabled: bool = True,
    native_comparison: bool = True,
    ocr_engineering_comparison: bool = True,
    min_native_text_chars: int | None = None,
    ocr_model_dir: str | Path | None = None,
    local_vlm_enabled: bool = False,
    local_vlm_manifest: str | Path | None = None,
    local_vlm_max_tasks: int | None = None,
    local_vlm_per_page: int | None = None,
) -> Any:
    """Build the explicit full-review engine configuration.

    The caller must pass the exact isolated data directory. OCR is requested
    through ``Config`` flags, so a frozen build without the qualification marker
    still refuses it in :mod:`bim_engine.ocr_feature`; the helper never sneaks an
    environment variable into the process. Local VLM assistance is a separate
    explicit opt-in and never selects a cloud provider.
    """

    from .config import Config

    kwargs: dict[str, Any] = {
        "data_dir": Path(data_dir),
        "native_dimension_comparison_enabled": bool(native_comparison),
        "ocr_engineering_comparison_enabled": bool(
            ocr_enabled and ocr_engineering_comparison
        ),
        "ocr_experimental_enabled": bool(ocr_enabled),
        "ocr_fusion_enabled": bool(ocr_enabled),
        "local_vlm_enabled": bool(local_vlm_enabled),
    }
    if source_root is not None:
        kwargs["source_root"] = Path(source_root)
    if min_native_text_chars is not None:
        kwargs["min_native_text_chars"] = int(min_native_text_chars)
    if ocr_model_dir is not None:
        kwargs["ocr_model_dir"] = Path(ocr_model_dir)
    if local_vlm_manifest is not None:
        kwargs["local_vlm_manifest"] = Path(local_vlm_manifest)
    if local_vlm_max_tasks is not None:
        kwargs["local_vlm_max_tasks"] = int(local_vlm_max_tasks)
    if local_vlm_per_page is not None:
        kwargs["local_vlm_per_page"] = int(local_vlm_per_page)
    return Config(**kwargs)


def apply_full_review_config(config: Any) -> Any:
    """Enable the accepted offline stages on an existing Config (in place)."""

    config.native_dimension_comparison_enabled = True
    config.ocr_engineering_comparison_enabled = True
    config.ocr_experimental_enabled = True
    config.ocr_fusion_enabled = True
    # CONSTRUCTION REVIEW-27: the bounded advisory raster apparatus pass is part
    # of the OCR-required full review. It never enables OCR by itself and never
    # changes native detection, comparison or finding authority.
    config.raster_apparatus_enabled = True
    return config

def full_review_capabilities(config: Any) -> dict[str, Any]:
    from .ocr_feature import (
        is_frozen_build,
        ocr_feature_enabled,
        ocr_fusion_enabled,
        qualification_build_authorized,
    )

    return {
        "version": FULL_OFFLINE_REVIEW_VERSION,
        "profile": FULL_OFFLINE_REVIEW_PROFILE,
        "native_comparison": bool(
            getattr(config, "native_dimension_comparison_enabled", False)
        ),
        "ocr_requested": bool(getattr(config, "ocr_fusion_enabled", False)),
        "ocr_feature_enabled": bool(ocr_feature_enabled(config)),
        "ocr_fusion_enabled": bool(ocr_fusion_enabled(config)),
        "ocr_engineering_comparison": bool(
            getattr(config, "ocr_engineering_comparison_enabled", False)
        ),
        "frozen_build": bool(is_frozen_build()),
        "qualification_authorized": bool(qualification_build_authorized()),
        "provider_required": False,
        "local_vlm_requested": bool(
            getattr(config, "local_vlm_enabled", False)
        ),
    }


def ocr_status(config: Any) -> dict[str, Any]:
    """Report local OCR readiness without initialising inference or a network call.

    ``available`` requires the build gate, the explicit fusion opt-in, verified
    pinned model files and an importable local backend. The detailed ``doctor``
    payload is preserved so the UI can state the real limitation (missing model,
    missing backend, frozen build without marker, ...).
    """

    from .ocr_engine import OcrEngine, OcrEngineConfig
    from .ocr_feature import resolve_ocr_model_dir

    capabilities = full_review_capabilities(config)
    payload: dict[str, Any] = {
        **capabilities,
        "state": "unavailable",
        "available": False,
        "reason": None,
        "doctor": None,
        "model_dir": None,
        "model_dir_authorized": None,
        # Truthful performance expectation: local OCR is inference-bound and a
        # large raster page is bounded at a safe region boundary. The value is
        # reported so the UI can state the real limitation before a long run.
        "page_time_budget_s": float(
            getattr(config, "ocr_page_time_budget_s", 0.0) or 0.0
        ),
    }
    selected_model_dir, refusal = resolve_ocr_model_dir(config)
    if refusal is not None:
        payload["qualification"] = refusal.to_dict()
        payload["model_dir_authorized"] = False
        payload["reason"] = f"{refusal.code}: {refusal.message}"
        payload["models_verified"] = False
        payload["backend_available"] = False
        return payload
    if capabilities["frozen_build"]:
        payload["model_dir_authorized"] = True
        from .ocr_feature import qualification_build_status

        payload["qualification"] = qualification_build_status().to_dict()
    payload["model_dir"] = (
        str(selected_model_dir) if selected_model_dir is not None else None
    )
    if not capabilities["ocr_fusion_enabled"]:
        payload["state"] = "disabled"
        payload["reason"] = "local OCR is not enabled for this review profile"
    try:
        engine = OcrEngine(
            OcrEngineConfig(
                model_dir=selected_model_dir,
                num_threads=int(getattr(config, "ocr_num_threads", 2) or 2),
                inter_op_threads=int(
                    getattr(config, "ocr_inter_op_threads", 1) or 1
                ),
                max_image_pixels=int(
                    getattr(config, "ocr_max_image_pixels", 0) or 0
                ),
                min_confidence=float(
                    getattr(config, "ocr_min_confidence", 0.0) or 0.0
                ),
            )
        )
        doctor = engine.doctor()
    except Exception as exc:  # local dependency/model failure, never a provider
        payload["reason"] = f"{exc.__class__.__name__}: {exc}"
        return payload
    payload["doctor"] = doctor
    payload["models_verified"] = bool(doctor.get("models_verified"))
    payload["backend_available"] = bool(doctor.get("backend_available"))
    payload["manifest_id"] = doctor.get("manifest_id")
    payload["composite_model_sha256"] = doctor.get("composite_model_sha256")
    payload["engine"] = doctor.get("engine")
    payload["engine_version"] = doctor.get("engine_version")
    payload["runtime"] = doctor.get("runtime")
    if not doctor.get("models_verified"):
        payload["reason"] = "pinned OCR model files are missing or do not match the manifest"
        return payload
    if not doctor.get("backend_available"):
        payload["reason"] = "the local OCR backend (rapidocr/onnxruntime) is unavailable"
        return payload
    payload["available"] = bool(capabilities["ocr_fusion_enabled"])
    if payload["available"]:
        payload["state"] = "available"
        payload["reason"] = None
    return payload


def local_vlm_status(config: Any, *, verify_hashes: bool = False) -> dict[str, Any]:
    """Report local visual-assistance readiness without inference or network use."""

    from .local_vlm import local_vlm_status as _status

    payload = _status(config, verify_hashes=verify_hashes)
    payload["profile"] = FULL_OFFLINE_REVIEW_PROFILE
    payload["purpose"] = "advisory_visual_candidate_selection"
    payload["engineering_authority"] = "none"
    return payload


__all__ = [
    "FULL_OFFLINE_REVIEW_PROFILE",
    "FULL_OFFLINE_REVIEW_VERSION",
    "apply_full_review_config",
    "build_full_review_config",
    "full_review_capabilities",
    "local_vlm_status",
    "ocr_status",
]
