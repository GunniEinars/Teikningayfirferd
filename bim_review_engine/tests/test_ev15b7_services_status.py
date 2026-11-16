"""EV-15B-7: the services report states only what was probed."""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.services_status import build_services_status


def _ocr(available, reason=None):
    return lambda _cfg: {"available": available, "state": "available" if available else "unavailable", "reason": reason, "doctor": {"engine": "rapidocr", "engine_version": "3.10.0", "models_verified": available}}


def _vlm(available, reason=None):
    return lambda _cfg: {"available": available, "state": "x", "reason": reason}


def _by_key(report):
    return {s["key"]: s for s in report["services"]}


def test_every_service_is_reported_with_a_role():
    report = build_services_status(SimpleNamespace(), ocr_status_fn=_ocr(True), local_vlm_status_fn=_vlm(False, "frozen_build_not_packaged"))
    services = _by_key(report)
    assert set(services) == {"pdf_reader", "vector_geometry", "raster_stack", "ocr", "raster_dimension_apparatus", "local_vlm"}
    assert services["pdf_reader"]["role"] == "always"
    assert services["ocr"]["role"] == "as_needed"
    assert services["local_vlm"]["role"] == "optional"


def test_available_service_has_no_reason_and_unavailable_keeps_the_real_reason():
    report = build_services_status(SimpleNamespace(), ocr_status_fn=_ocr(False, "models missing"), local_vlm_status_fn=_vlm(False, "frozen_build_not_packaged"))
    services = _by_key(report)
    assert services["ocr"]["available"] is False and services["ocr"]["reason"] == "models missing"
    assert services["local_vlm"]["reason"] == "frozen_build_not_packaged"
    assert services["pdf_reader"]["reason"] is None


def test_optional_local_vlm_never_makes_core_unavailable():
    ok = build_services_status(SimpleNamespace(), ocr_status_fn=_ocr(True), local_vlm_status_fn=_vlm(False, "x"))
    assert ok["all_core_available"] is True
    bad = build_services_status(SimpleNamespace(), ocr_status_fn=_ocr(False, "x"), local_vlm_status_fn=_vlm(True))
    assert bad["all_core_available"] is False


def test_apparatus_follows_ocr_and_raster_stack():
    report = build_services_status(SimpleNamespace(), ocr_status_fn=_ocr(False, "x"), local_vlm_status_fn=_vlm(False))
    assert _by_key(report)["raster_dimension_apparatus"]["available"] is False


def test_probe_exceptions_are_reported_not_raised():
    def boom(_cfg):
        raise RuntimeError("backend exploded")
    report = build_services_status(SimpleNamespace(), ocr_status_fn=boom, local_vlm_status_fn=boom)
    services = _by_key(report)
    assert services["ocr"]["available"] is False and "backend exploded" in services["ocr"]["reason"]
