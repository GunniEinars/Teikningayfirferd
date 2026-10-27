"""Installer Phase 1-S: frozen OCR model-directory authority.

The qualification gate validates the bundled approved payload.  These tests pin
the other half of that contract: a qualified frozen engine must actually *load*
that same directory, not a caller-supplied ``--ocr-model-dir`` override, and a
self-consistent alternate manifest or unapproved model bytes must never be
treated as verified.

The frozen-runtime matrix lives in ``test_installer_phase1_frozen_ocr.py``.
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
from pathlib import Path

import pytest

from bim_engine import ocr_feature
from bim_engine import ocr_model_approval as approved
from bim_engine.config import Config
from bim_engine.ocr_engine import (
    OcrEngine,
    OcrEngineConfig,
    OcrEngineError,
    OcrModelManifest,
)
from bim_engine.ocr_trust import QualificationResult, evaluate_model_dir_override

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "bim_review_engine" / "bim_engine" / "ocr_models"
APPROVED_DIR = ocr_feature.OCR_QUALIFICATION_MARKER.parent


def _authorized() -> QualificationResult:
    return QualificationResult(
        authorized=True,
        code="ocr_qualification_authorized",
        message="approved test bundle",
        detail={},
        marker_path=str(APPROVED_DIR / approved.QUALIFICATION_MARKER_NAME),
        marker_sha256="A" * 64,
        manifest_id=approved.APPROVED_OCR_MANIFEST_ID,
        composite_model_sha256=approved.APPROVED_OCR_COMPOSITE_SHA256,
        models=("cls", "det", "rec"),
    )


def _config(tmp_path: Path, model_dir: str | Path | None = None) -> Config:
    return Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_model_dir=model_dir,
    )


def _freeze(monkeypatch, authorized: bool = True) -> None:
    monkeypatch.setattr(ocr_feature, "is_frozen_build", lambda: True)
    monkeypatch.setattr(
        ocr_feature,
        "qualification_build_status",
        lambda refresh=False: _authorized()
        if authorized
        else QualificationResult(
            authorized=False,
            code="frozen_build_ocr_not_qualified",
            message="no qualification marker",
            detail={},
        ),
    )


def _make_junction(link: Path, target: Path) -> bool:
    try:
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return completed.returncode == 0 and link.exists()


def test_source_development_still_honours_an_explicit_model_dir(tmp_path):
    alternate = tmp_path / "dev-models"
    alternate.mkdir()
    cfg = _config(tmp_path, alternate)
    selected, refusal = ocr_feature.resolve_ocr_model_dir(cfg)
    assert refusal is None
    assert selected == alternate.resolve()


def test_frozen_build_without_override_uses_the_bundled_approved_dir(
    monkeypatch, tmp_path
):
    _freeze(monkeypatch)
    selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path))
    assert refusal is None
    assert selected == APPROVED_DIR


def test_frozen_build_accepts_an_explicit_exact_approved_path(monkeypatch, tmp_path):
    _freeze(monkeypatch)
    cfg = _config(tmp_path, APPROVED_DIR)
    selected, refusal = ocr_feature.resolve_ocr_model_dir(cfg)
    assert refusal is None
    assert selected == APPROVED_DIR


def test_frozen_build_refuses_an_alternate_directory(monkeypatch, tmp_path):
    _freeze(monkeypatch)
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path, alternate))
    assert selected is None
    assert refusal is not None
    assert refusal.code == "ocr_qualification_model_dir_unapproved"


def test_frozen_build_refuses_relative_and_traversal_overrides(monkeypatch, tmp_path):
    _freeze(monkeypatch)
    for raw in (
        Path("relative-models"),
        Path("..") / "alternate-models",
        tmp_path / "sub" / ".." / "alternate-models",
    ):
        selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path, raw))
        assert selected is None, raw
        assert refusal is not None, raw
        assert refusal.code == "ocr_qualification_path_escape", (raw, refusal)
        assert refusal.detail.get("reason") in {"relative_path", "path_traversal"}


def test_frozen_build_refuses_a_junction_override(monkeypatch, tmp_path):
    _freeze(monkeypatch)
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    link = tmp_path / "linked-alt"
    if not _make_junction(link, alternate):
        pytest.skip("junction creation is not permitted in this environment")
    selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path, link))
    assert selected is None
    assert refusal is not None
    assert refusal.code == "ocr_qualification_path_escape"


def test_frozen_build_refuses_even_a_link_back_to_the_approved_dir(
    monkeypatch, tmp_path
):
    _freeze(monkeypatch)
    link = tmp_path / "linked-approved"
    try:
        os.symlink(APPROVED_DIR, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not available")
    selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path, link))
    assert selected is None
    assert refusal is not None
    assert refusal.code == "ocr_qualification_path_escape"


def test_frozen_build_without_authorization_refuses_ocr(monkeypatch, tmp_path):
    _freeze(monkeypatch, authorized=False)
    selected, refusal = ocr_feature.resolve_ocr_model_dir(_config(tmp_path))
    assert selected is None
    assert refusal is not None
    assert refusal.code == "frozen_build_ocr_not_qualified"


def test_build_refusal_surfaces_an_unapproved_override(monkeypatch, tmp_path):
    _freeze(monkeypatch)
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    refusal = ocr_feature.ocr_build_refusal(_config(tmp_path, alternate))
    assert refusal is not None
    assert refusal.code == "ocr_qualification_model_dir_unapproved"


def test_override_evaluator_is_deterministic(monkeypatch, tmp_path):
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    first = evaluate_model_dir_override(alternate, approved_dir=APPROVED_DIR)
    second = evaluate_model_dir_override(alternate, approved_dir=APPROVED_DIR)
    assert first is not None and second is not None
    assert first.to_dict() == second.to_dict()


def test_ocr_engine_refuses_a_non_bundled_dir_in_a_frozen_build(monkeypatch, tmp_path):
    monkeypatch.setattr("bim_engine.ocr_engine._frozen_build", lambda: True)
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    with pytest.raises(OcrEngineError) as excinfo:
        OcrEngine(OcrEngineConfig(model_dir=alternate))
    assert excinfo.value.code.value == "model_dir_unapproved"


def test_ocr_engine_rechecks_the_compiled_approval_record_before_loading(
    monkeypatch,
):
    monkeypatch.setattr("bim_engine.ocr_engine._frozen_build", lambda: True)
    manifest = OcrModelManifest.load(SOURCE / "manifest.json")
    tampered = dataclasses.replace(
        manifest,
        manifest_id="unapproved-alt-identity",
    )
    engine = OcrEngine(
        OcrEngineConfig(model_dir=APPROVED_DIR, verify_assets=False),
        manifest=tampered,
    )
    with pytest.raises(OcrEngineError) as excinfo:
        engine.verify_models()
    assert excinfo.value.code.value == "model_bundle_unapproved"
    assert "manifest_id" in excinfo.value.detail["mismatches"]


def test_ocr_status_reports_the_refused_override_and_keeps_ocr_unavailable(
    monkeypatch, tmp_path
):
    from bim_engine.offline_review import ocr_status

    _freeze(monkeypatch)
    alternate = tmp_path / "alt-good"
    alternate.mkdir()
    payload = ocr_status(_config(tmp_path, alternate))
    assert payload["available"] is False
    assert payload["models_verified"] is False
    assert payload["backend_available"] is False
    assert payload["model_dir_authorized"] is False
    assert payload["model_dir"] is None
    assert "ocr_qualification_model_dir_unapproved" in payload["reason"]
    assert payload["qualification"]["code"] == "ocr_qualification_model_dir_unapproved"
