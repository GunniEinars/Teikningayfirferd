"""EV-15B-7: one honest readiness report for every local analysis service.

The full drawing review decides per page which services to use (native text and
geometry, OCR, raster dimension apparatus, local visual assistance); this report
tells the operator which of those services can actually run in this process. Every
entry is the result of a real probe (an import, the OCR doctor, the local-VLM
status). Nothing is asserted that was not probed, and a service that is simply not
needed for a given set is never reported as unavailable: ``available`` describes the
capability, not whether a particular analysis used it.

The report never runs inference, never writes, and never touches the network. The
external AI provider is deliberately not probed here: it is a separate, optional,
consent-bound addition and its configuration lives in the desktop settings.
"""

from __future__ import annotations

from typing import Any, Callable

SERVICES_STATUS_VERSION = "1.0.0"

#: ``role`` says when the service is used, not whether it is available.
ROLE_ALWAYS = "always"
ROLE_AS_NEEDED = "as_needed"
ROLE_OPTIONAL = "optional"


def _probe_import(module: str, version_attr: str = "__version__") -> tuple[bool, str | None, str | None]:
    try:
        imported = __import__(module)
    except Exception as exc:  # noqa: BLE001 - report the real limitation
        return False, None, f"{exc.__class__.__name__}: {exc}"
    version = getattr(imported, version_attr, None)
    return True, str(version) if version is not None else None, None


def _entry(
    key: str,
    *,
    available: bool,
    role: str,
    version: str | None = None,
    reason: str | None = None,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "key": key,
        "available": bool(available),
        "state": "available" if available else "unavailable",
        "role": role,
        "version": version,
        "reason": None if available else reason,
        "detail": detail or {},
    }


def build_services_status(
    config: Any,
    *,
    ocr_status_fn: Callable[[Any], dict[str, Any]] | None = None,
    local_vlm_status_fn: Callable[[Any], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Probe every local analysis service and return the combined report."""

    services: list[dict[str, Any]] = []

    ok, version, reason = _probe_import("fitz", "VersionBind")
    services.append(
        _entry("pdf_reader", available=ok, role=ROLE_ALWAYS, version=version, reason=reason)
    )

    ok, version, reason = _probe_import("shapely")
    services.append(
        _entry("vector_geometry", available=ok, role=ROLE_ALWAYS, version=version, reason=reason)
    )

    np_ok, np_version, np_reason = _probe_import("numpy")
    cv_ok, cv_version, cv_reason = _probe_import("cv2")
    raster_reason = None
    if not np_ok:
        raster_reason = f"numpy: {np_reason}"
    services.append(
        _entry(
            "raster_stack",
            available=np_ok,
            role=ROLE_AS_NEEDED,
            version=np_version,
            reason=raster_reason,
            detail={"opencv": cv_version if cv_ok else None, "opencv_reason": None if cv_ok else cv_reason},
        )
    )

    if ocr_status_fn is None:
        from .offline_review import ocr_status as ocr_status_fn  # type: ignore[assignment]
    try:
        ocr = ocr_status_fn(config)  # type: ignore[misc]
    except Exception as exc:  # noqa: BLE001
        ocr = {"available": False, "reason": f"{exc.__class__.__name__}: {exc}"}
    doctor = ocr.get("doctor") or {}
    ocr_available = bool(ocr.get("available"))
    services.append(
        _entry(
            "ocr",
            available=ocr_available,
            role=ROLE_AS_NEEDED,
            version=doctor.get("engine_version"),
            reason=ocr.get("reason") or ("OCR state: " + str(ocr.get("state"))),
            detail={
                "engine": doctor.get("engine"),
                "runtime": doctor.get("runtime"),
                "runtime_version": doctor.get("runtime_version"),
                "models_verified": doctor.get("models_verified"),
                "backend_available": doctor.get("backend_available"),
            },
        )
    )

    # The advisory raster dimension apparatus is part of the OCR-required full review
    # and only needs the raster stack plus OCR; report it from those two probes.
    apparatus_ok = np_ok and ocr_available
    services.append(
        _entry(
            "raster_dimension_apparatus",
            available=apparatus_ok,
            role=ROLE_AS_NEEDED,
            reason=(
                "requires the raster stack" if not np_ok else "requires local OCR"
            ),
        )
    )

    if local_vlm_status_fn is None:
        from .offline_review import local_vlm_status as local_vlm_status_fn  # type: ignore[assignment]
    try:
        vlm = local_vlm_status_fn(config)  # type: ignore[misc]
    except Exception as exc:  # noqa: BLE001
        vlm = {"available": False, "reason": f"{exc.__class__.__name__}: {exc}"}
    services.append(
        _entry(
            "local_vlm",
            available=bool(vlm.get("available")),
            role=ROLE_OPTIONAL,
            reason=vlm.get("reason") or ("local VLM state: " + str(vlm.get("state"))),
        )
    )

    return {
        "version": SERVICES_STATUS_VERSION,
        "services": services,
        "all_core_available": all(
            s["available"] for s in services if s["role"] in (ROLE_ALWAYS, ROLE_AS_NEEDED)
        ),
    }
