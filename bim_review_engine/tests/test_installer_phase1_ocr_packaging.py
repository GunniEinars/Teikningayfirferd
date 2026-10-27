"""Installer Phase 1 packaging guard: frozen offline OCR dependencies.

These are static/packaging checks. They do not build or install anything and do
not require the OCR environment. The real frozen-engine proof is recorded in
``INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md``.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "desktop" / "packaging" / "bim_bridge.spec"
BUILD = REPO / "build_release.ps1"
QUALIFICATION = REPO / "desktop" / "packaging" / "qualification.ps1"
OCR_HELPER = REPO / "desktop" / "packaging" / "ocr_packaging.ps1"
OCR_FEATURE = REPO / "bim_review_engine" / "bim_engine" / "ocr_feature.py"
OCR_MODEL_DIR = REPO / "bim_review_engine" / "bim_engine" / "ocr_models"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_spec_collects_the_ocr_runtime_and_models_only_on_request():
    text = SPEC.read_text(encoding="utf-8")
    assert 'BIM_OCR_PACKAGING' in text
    assert 'collect_submodules(' in text and 'rapidocr' in text
    assert 'collect_dynamic_libs("onnxruntime")' in text
    assert 'collect_dynamic_libs("cv2")' in text
    assert 'collect_data_files(' in text
    assert '**/*.yaml' in text
    assert 'excludes=["models"]' in text
    assert 'OCR_MODEL_DIR' in text
    assert '"bim_engine/ocr_models"' in text
    assert 'OCR_MARKER' in text
    assert 'Refusing to bundle an OCR qualification marker' in text
    assert 'requirements-ocr.txt' in text
    # OCR-only packages are explicitly excluded when the qualification switch is
    # off; the OCR branch still collects Pillow.
    assert 'OCR_RUNTIME_PACKAGES' in text
    assert 'if not OCR_PACKAGING:' in text
    assert '_excludes += OCR_RUNTIME_PACKAGES' in text
    assert '"PIL"' in text
    assert 'excludes=_excludes' in text
    assert 'Refusing native-only freeze' in text
    assert '"ocr_models" in parts' in text
    assert '"pytesseract"' in text


def test_build_script_enforces_native_only_package_boundary_and_toolchain():
    text = BUILD.read_text(encoding="utf-8")
    assert 'Assert-NativeOnlyFrozenEngine' in text
    assert 'Assert-OcrQualificationMarker' in text
    assert 'Assert-FreezeToolchain' in text
    assert 'native_isolation' in text
    assert 'requirements-ocr.txt' in text
    assert '-QualificationOcr is only valid with -Channel qualification' in text
    helper = OCR_HELPER.read_text(encoding="utf-8")
    assert 'function Assert-NativeOnlyFrozenEngine' in helper
    assert 'function Assert-OcrQualificationMarker' in helper
    assert '$script:OcrMarkerVersion = \'1.1.0\'' in helper
    assert 'engine_executable_sha256' in helper


def test_build_script_has_an_explicit_bounded_ocr_switch_and_marker_guard():
    text = BUILD.read_text(encoding="utf-8")
    assert '[switch]$QualificationOcr' in text
    assert '[switch]$FreezeOnly' in text
    assert '$env:BIM_OCR_PACKAGING = \'1\'' in text
    assert 'Assert-OcrFrozenPayload' in text
    assert 'Write-OcrQualificationMarker' in text
    assert 'Assert-NoOcrQualificationMarker' in text
    assert '-OcrQualification $ocrEvidence' in text
    assert 'QualificationOcr' in text
    assert 'no desktop application or installer was built' in text


def test_ocr_helper_never_writes_a_marker_into_the_source_tree():
    text = OCR_HELPER.read_text(encoding="utf-8")
    assert 'Write-OcrQualificationMarker' in text
    assert 'QUALIFICATION_AUTHORIZED' in text
    assert 'Assert-NoOcrQualificationMarker' in text
    assert 'Assert-OcrFrozenPayload' in text
    assert 'Get-OcrCompositeModelSha256' in text
    assert 'Refusing to bundle an OCR qualification marker from the source' in SPEC.read_text(encoding="utf-8")


def test_manifest_records_ocr_qualification_additively():
    text = QUALIFICATION.read_text(encoding="utf-8")
    assert 'OcrQualification' in text
    assert '$m.ocr_qualification = $OcrQualification' in text
    assert 'qualification_ocr = $true' in text
    match = re.search(r"PackagingWorkflowVersion\s*=\s*'([0-9.]+)'", text)
    assert match is not None
    assert tuple(int(part) for part in match.group(1).split(".")) >= (1, 4, 0)


def test_marker_constant_is_the_frozen_model_directory():
    text = OCR_FEATURE.read_text(encoding="utf-8")
    assert 'ocr_models' in text
    assert 'QUALIFICATION_AUTHORIZED' in text
    assert 'Path(__file__).resolve().parent / "ocr_models"' in text


def test_model_manifest_hashes_and_licences_match_the_source_bundle():
    manifest = json.loads((OCR_MODEL_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["engine"]["execution_provider"] == "CPUExecutionProvider"
    assert manifest["engine"]["deployment"] == "offline-bundled"
    assert manifest["redistribution"]["runtime_downloads_allowed"] is False
    for spec in manifest["models"].values():
        path = OCR_MODEL_DIR / spec["file"]
        assert path.is_file(), path
        assert path.stat().st_size == int(spec["size_bytes"])
        assert _sha256(path) == str(spec["sha256"]).upper()
    assert (OCR_MODEL_DIR / "LICENSE-APACHE-2.0.txt").is_file()
    assert (OCR_MODEL_DIR / "MODEL_LICENSES.md").is_file()
    assert not (OCR_MODEL_DIR / "QUALIFICATION_AUTHORIZED").exists()
