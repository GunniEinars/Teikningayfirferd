"""Installer Phase 1-R: strict OCR qualification and native-only isolation.

These tests run in the ordinary Python environment.  They validate the actual
approved source model bundle by hard-linking the real model files into a
temporary payload; no OCR runtime is imported.  The frozen-runtime equivalent is
recorded in ``test_installer_phase1_frozen_ocr.py`` and the Phase 1-R evidence
document.

The tests are deliberately non-destructive: they never write into the source
model directory and never create a marker there.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from bim_engine import ocr_model_approval as approved
from bim_engine.ocr_engine import (
    ONNXRUNTIME_REQUIRED_VERSION,
    RAPIDOCR_REQUIRED_VERSION,
    OcrModelManifest,
)
from bim_engine.ocr_trust import evaluate_qualification

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "bim_review_engine" / "bim_engine" / "ocr_models"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _composite(manifest: dict) -> str:
    parts = [
        str(manifest["manifest_id"]),
        str(manifest["engine"]["id"]),
        str(manifest["engine"]["version"]),
        str(manifest["engine"]["runtime"]),
        str(manifest["engine"]["runtime_version"]),
    ]
    for key in sorted(manifest["models"]):
        parts.append(f"{key}:{str(manifest['models'][key]['sha256']).upper()}")
    return _sha256_bytes("|".join(parts).encode("utf-8"))


def _source_manifest() -> dict:
    return json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))


def _marker(
    exe: Path,
    *,
    manifest: dict | None = None,
    overrides: dict | None = None,
) -> dict:
    manifest = manifest or _source_manifest()
    data = {
        "kind": approved.QUALIFICATION_MARKER_KIND,
        "marker_version": approved.QUALIFICATION_MARKER_VERSION,
        "qualification_id": "test-qualification",
        "build_id": "test-build",
        "source_commit": "7f64903ceacaaf2a60d1386560e34ebd8933b4f7",
        "created_at_utc": "2026-10-27T00:00:00Z",
        "build_switch": approved.QUALIFICATION_BUILD_SWITCH,
        "manifest_version": manifest["manifest_version"],
        "manifest_id": manifest["manifest_id"],
        "composite_model_sha256": _composite(manifest),
        "engine": manifest["engine"]["id"],
        "engine_version": manifest["engine"]["version"],
        "runtime": manifest["engine"]["runtime"],
        "runtime_version": manifest["engine"]["runtime_version"],
        "execution_provider": manifest["engine"]["execution_provider"],
        "engine_executable_sha256": _sha256_file(exe),
        "models": [
            {
                "key": key,
                "model_id": manifest["models"][key]["model_id"],
                "file": manifest["models"][key]["file"],
                "size_bytes": int(manifest["models"][key]["size_bytes"]),
                "sha256": str(manifest["models"][key]["sha256"]).upper(),
            }
            for key in sorted(manifest["models"])
        ],
    }
    if overrides:
        data.update(overrides)
    return data


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _make_bundle(tmp_path: Path, *, copy_models: bool = False) -> tuple[Path, Path]:
    model_dir = tmp_path / "ocr_models"
    models_dir = model_dir / "models"
    models_dir.mkdir(parents=True)
    manifest = _source_manifest()
    for spec in manifest["models"].values():
        source = SOURCE / spec["file"]
        target = models_dir / Path(spec["file"]).name
        if copy_models:
            shutil.copy2(source, target)
        else:
            try:
                os.link(source, target)
            except OSError:
                shutil.copy2(source, target)
    for name in (approved.APPROVED_OCR_LICENSE_FILE, approved.APPROVED_OCR_NOTICE_FILE):
        shutil.copy2(SOURCE / name, model_dir / name)
    _write_json(model_dir / "manifest.json", manifest)
    exe = tmp_path / "bim_bridge.exe"
    exe.write_bytes(b"synthetic frozen bridge executable")
    _write_json(model_dir / approved.QUALIFICATION_MARKER_NAME, _marker(exe, manifest=manifest))
    return model_dir, exe


def _evaluate(model_dir: Path, exe: Path | None = None):
    return evaluate_qualification(
        model_dir,
        require_runtime_components=False,
        engine_executable=exe,
    )


def test_source_manifest_matches_the_compiled_approval_record():
    manifest = _source_manifest()
    assert approved.APPROVED_OCR_MANIFEST_VERSION == manifest["manifest_version"]
    assert approved.APPROVED_OCR_MANIFEST_ID == manifest["manifest_id"]
    assert approved.APPROVED_OCR_ENGINE_ID == manifest["engine"]["id"]
    assert approved.APPROVED_OCR_ENGINE_VERSION == manifest["engine"]["version"]
    assert approved.APPROVED_OCR_RUNTIME == manifest["engine"]["runtime"]
    assert approved.APPROVED_OCR_RUNTIME_VERSION == manifest["engine"]["runtime_version"]
    assert (
        approved.APPROVED_OCR_EXECUTION_PROVIDER
        == manifest["engine"]["execution_provider"]
    )
    assert manifest["engine"]["deployment"] == approved.APPROVED_OCR_ENGINE_DEPLOYMENT
    assert manifest["engine"]["gpu"] is approved.APPROVED_OCR_ENGINE_GPU
    assert (
        manifest["redistribution"]["offline_only"]
        is approved.APPROVED_OCR_OFFLINE_ONLY
    )
    assert (
        manifest["redistribution"]["runtime_downloads_allowed"]
        is approved.APPROVED_OCR_RUNTIME_DOWNLOADS_ALLOWED
    )
    assert set(manifest["models"]) == set(approved.APPROVED_OCR_MODELS)
    for key, expected in approved.APPROVED_OCR_MODELS.items():
        actual = manifest["models"][key]
        assert actual["model_id"] == expected["model_id"]
        assert actual["file"] == expected["file"]
        assert str(actual["sha256"]).upper() == expected["sha256"]
        assert int(actual["size_bytes"]) == expected["size_bytes"]
        assert actual["task"] == expected["task"]
        assert actual["format"] == expected["format"]
    assert _composite(manifest) == approved.APPROVED_OCR_COMPOSITE_SHA256
    assert RAPIDOCR_REQUIRED_VERSION == approved.APPROVED_OCR_ENGINE_VERSION
    assert ONNXRUNTIME_REQUIRED_VERSION == approved.APPROVED_OCR_RUNTIME_VERSION


def test_valid_authorized_bundle_is_accepted(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    result = _evaluate(model_dir, exe)
    assert result.authorized is True, result
    assert result.code == "ocr_qualification_authorized"
    assert result.manifest_id == approved.APPROVED_OCR_MANIFEST_ID
    assert result.composite_model_sha256 == approved.APPROVED_OCR_COMPOSITE_SHA256
    assert result.models == ("cls", "det", "rec")
    assert result.marker_sha256


def test_missing_marker_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    (model_dir / approved.QUALIFICATION_MARKER_NAME).unlink()
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "frozen_build_ocr_not_qualified"


@pytest.mark.parametrize("payload", [b"", b"x", b"{not-json", b"[]"])
def test_empty_truncated_or_malformed_marker_is_refused(tmp_path, payload):
    model_dir, exe = _make_bundle(tmp_path)
    marker = model_dir / approved.QUALIFICATION_MARKER_NAME
    marker.unlink()
    marker.write_bytes(payload)
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_marker_invalid"


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "not-a-real-qualification"},
        {"marker_version": "0.9.0"},
        {"build_switch": "-NotTheOcrSwitch"},
        {"source_commit": "not-a-commit"},
    ],
)
def test_wrong_marker_schema_is_refused(tmp_path, overrides):
    model_dir, exe = _make_bundle(tmp_path)
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(exe, overrides=overrides),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_marker_invalid"


def test_release_ocr_build_switch_is_accepted(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(
            exe,
            overrides={
                "build_switch": approved.RELEASE_QUALIFICATION_BUILD_SWITCH
            },
        ),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is True


def test_wrong_declared_composite_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(exe, overrides={"composite_model_sha256": "0" * 64}),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_payload_mismatch"


def test_wrong_marker_model_identity_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    document = _marker(exe)
    document["models"][0]["model_id"] = "not-the-approved-model"
    _write_json(model_dir / approved.QUALIFICATION_MARKER_NAME, document)
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_payload_mismatch"


def test_non_string_marker_model_key_is_refused_not_crashed(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    document = _marker(exe)
    document["models"][0]["key"] = []
    _write_json(model_dir / approved.QUALIFICATION_MARKER_NAME, document)
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_marker_invalid"


def test_marker_for_another_engine_executable_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    other_exe = tmp_path / "other.exe"
    other_exe.write_bytes(b"another build")
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(other_exe),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_payload_mismatch"


def test_model_modified_without_manifest_update_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path, copy_models=True)
    model = model_dir / "models" / "PP-OCRv6_det_small.onnx"
    model.write_bytes(b"modified-model-without-manifest-update")
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_model_mismatch"


def test_model_and_manifest_edited_together_are_refused_without_trusted_approval(
    tmp_path,
):
    model_dir, exe = _make_bundle(tmp_path, copy_models=True)
    model = model_dir / "models" / "PP-OCRv6_det_small.onnx"
    model.write_bytes(b"self-consistent-but-unapproved-model")
    manifest = _source_manifest()
    manifest["models"]["det"]["sha256"] = _sha256_file(model)
    manifest["models"]["det"]["size_bytes"] = model.stat().st_size
    _write_json(model_dir / "manifest.json", manifest)
    # The marker still declares the approved composite.  The bundled manifest is
    # self-consistent with the modified model, but it does not match the
    # compiled approval record.
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(exe, manifest=_source_manifest()),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code in {
        "ocr_qualification_manifest_unapproved",
        "ocr_qualification_payload_mismatch",
    }


def test_model_manifest_and_marker_replaced_together_are_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path, copy_models=True)
    model = model_dir / "models" / "PP-OCRv6_det_small.onnx"
    model.write_bytes(b"fully-self-consistent-substitution")
    manifest = _source_manifest()
    manifest["models"]["det"]["sha256"] = _sha256_file(model)
    manifest["models"]["det"]["size_bytes"] = model.stat().st_size
    _write_json(model_dir / "manifest.json", manifest)
    _write_json(
        model_dir / approved.QUALIFICATION_MARKER_NAME,
        _marker(exe, manifest=manifest),
    )
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code in {
        "ocr_qualification_payload_mismatch",
        "ocr_qualification_manifest_unapproved",
    }


def test_missing_licence_or_notice_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    (model_dir / approved.APPROVED_OCR_LICENSE_FILE).unlink()
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code in {
        "ocr_qualification_resource_missing",
        "ocr_qualification_license_invalid",
    }


def test_missing_model_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    (model_dir / "models" / "PP-OCRv6_det_small.onnx").unlink()
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_model_missing"


def test_unexpected_additional_model_resource_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    (model_dir / "models" / "extra.onnx").write_bytes(b"unexpected")
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code == "ocr_qualification_unexpected_resource"


def test_model_path_traversal_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path, copy_models=True)
    manifest = _source_manifest()
    manifest["models"]["det"]["file"] = "../escape.onnx"
    _write_json(model_dir / "manifest.json", manifest)
    document = _marker(exe, manifest=manifest)
    _write_json(model_dir / approved.QUALIFICATION_MARKER_NAME, document)
    result = _evaluate(model_dir, exe)
    assert result.authorized is False
    assert result.code in {
        "ocr_qualification_manifest_unapproved",
        "ocr_qualification_model_mismatch",
        "ocr_qualification_path_escape",
        "ocr_qualification_payload_mismatch",
    }
    # The manifest loader itself must also reject the relative escape even when
    # called directly.
    loaded = OcrModelManifest.load(model_dir / "manifest.json")
    from bim_engine.ocr_engine import OcrEngineError

    with pytest.raises(OcrEngineError):
        loaded.model_path(model_dir, "det")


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


def test_symlink_or_junction_model_directory_is_refused(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    link = tmp_path / "linked_models"
    if not _make_junction(link, model_dir):
        pytest.skip("junction creation is not permitted in this environment")
    result = evaluate_qualification(
        link,
        marker_path=link / approved.QUALIFICATION_MARKER_NAME,
        require_runtime_components=False,
        engine_executable=exe,
    )
    assert result.authorized is False
    assert result.code == "ocr_qualification_path_escape"


def test_repeated_validation_is_consistent(tmp_path):
    model_dir, exe = _make_bundle(tmp_path)
    first = _evaluate(model_dir, exe)
    second = _evaluate(model_dir, exe)
    assert first.authorized is True
    assert second.authorized is True
    assert first.to_dict() == second.to_dict()
