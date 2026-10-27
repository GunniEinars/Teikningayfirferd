"""Source-controlled approval record for the bundled offline OCR models.

This module is the *independent trust anchor* used by the frozen runtime
qualification gate.  It deliberately does **not** read the bundled
``ocr_models/manifest.json`` to learn what is approved: the values below are
compiled into the engine and are independent of the editable manifest, the
staged qualification marker and the model files themselves.

Trust boundary
--------------

Within the shipped application the approved digest list in this module is
authoritative.  The marker is a build-time qualification record, not a
cryptographic signature; a SHA-256 value stored in a JSON file is not secret and
can be edited.  A self-consistent substitution of the model files, the bundled
manifest and the marker is therefore refused only because it does not match
these compiled constants.

This is **not** strong anti-tamper protection.  An attacker who can replace the
engine executable or edit this source module and rebuild/replace the engine can
change the trust anchor.  Strong local tamper resistance requires an operating
system/ACL boundary or an application signature verified by the operating
system, neither of which is introduced by this slice.  The remaining threat
model is recorded in ``INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md``.

When the approved bundle changes, update this module, the versioned model
manifest and the model files together, then re-freeze and re-verify.  The
source tests compare this record with ``ocr_models/manifest.json`` so an
accidental drift is caught before a build.
"""

from __future__ import annotations

# Frozen marker schema.  The marker is written only into the staged engine by
# ``build_release.ps1 -QualificationOcr`` (development qualification channel) or
# the explicit release-channel ``-ReleaseOcr`` authority.
QUALIFICATION_MARKER_KIND = "bim-ocr-qualification-authorization"
QUALIFICATION_MARKER_VERSION = "1.1.0"
QUALIFICATION_BUILD_SWITCH = "-QualificationOcr"
# Explicit release-channel packaging switch. It is deliberately distinct from
# the development qualification switch so a production release must be built
# with a named, reviewed authority instead of reusing the qualification channel.
RELEASE_QUALIFICATION_BUILD_SWITCH = "-ReleaseOcr"
QUALIFICATION_BUILD_SWITCHES = (
    QUALIFICATION_BUILD_SWITCH,
    RELEASE_QUALIFICATION_BUILD_SWITCH,
)
QUALIFICATION_MARKER_NAME = "QUALIFICATION_AUTHORIZED"

# Approved model bundle identity.  Keep in sync with the source-controlled
# ``ocr_models/manifest.json`` and the three vendored ONNX files.
APPROVED_OCR_MANIFEST_VERSION = "1.0.0"
APPROVED_OCR_MANIFEST_ID = "ppocrv6-small-onnx-rapidocr-3.10.0"
APPROVED_OCR_ENGINE_ID = "rapidocr"
APPROVED_OCR_ENGINE_VERSION = "3.10.0"
APPROVED_OCR_RUNTIME = "onnxruntime"
APPROVED_OCR_RUNTIME_VERSION = "1.31.0"
APPROVED_OCR_EXECUTION_PROVIDER = "CPUExecutionProvider"
APPROVED_OCR_ENGINE_DEPLOYMENT = "offline-bundled"
APPROVED_OCR_ENGINE_GPU = False
APPROVED_OCR_OFFLINE_ONLY = True
APPROVED_OCR_RUNTIME_DOWNLOADS_ALLOWED = False
APPROVED_OCR_LICENSE_FILE = "LICENSE-APACHE-2.0.txt"
APPROVED_OCR_NOTICE_FILE = "MODEL_LICENSES.md"

APPROVED_OCR_MODELS: dict[str, dict[str, object]] = {
    "det": {
        "model_id": "PP-OCRv6_small_det",
        "file": "models/PP-OCRv6_det_small.onnx",
        "sha256": "090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F",
        "size_bytes": 9_929_594,
        "task": "det",
        "format": "onnx",
    },
    "rec": {
        "model_id": "PP-OCRv6_small_rec",
        "file": "models/PP-OCRv6_rec_small.onnx",
        "sha256": "6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884",
        "size_bytes": 21_234_383,
        "task": "rec",
        "format": "onnx",
    },
    "cls": {
        "model_id": "ch_ppocr_mobile_v2.0_cls",
        "file": "models/ch_ppocr_mobile_v2.0_cls_mobile.onnx",
        "sha256": "E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C",
        "size_bytes": 585_532,
        "task": "cls",
        "format": "onnx",
    },
}

# Independently recorded composite digest (the same canonical construction used
# by ``OcrModelManifest.composite_model_sha256`` and the packaging helper).
APPROVED_OCR_COMPOSITE_SHA256 = (
    "8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179"
)

# Packages that must actually be present in a frozen OCR qualification build.
# The build spec asserts their exact pinned versions at freeze time; at runtime
# this list is a presence check, not a second dependency resolver.
APPROVED_OCR_RUNTIME_MODULES = ("rapidocr", "onnxruntime", "cv2", "PIL")

# Exact allowlist of entries permitted beside the model files.  The marker is
# added only after the freeze; the source tree contains the other entries.
APPROVED_OCR_MODEL_DIR_ENTRIES = frozenset(
    {
        "manifest.json",
        APPROVED_OCR_LICENSE_FILE,
        APPROVED_OCR_NOTICE_FILE,
        "models",
        QUALIFICATION_MARKER_NAME,
    }
)

__all__ = [
    "APPROVED_OCR_COMPOSITE_SHA256",
    "APPROVED_OCR_ENGINE_DEPLOYMENT",
    "APPROVED_OCR_ENGINE_GPU",
    "APPROVED_OCR_ENGINE_ID",
    "APPROVED_OCR_ENGINE_VERSION",
    "APPROVED_OCR_EXECUTION_PROVIDER",
    "APPROVED_OCR_LICENSE_FILE",
    "APPROVED_OCR_MANIFEST_ID",
    "APPROVED_OCR_MANIFEST_VERSION",
    "APPROVED_OCR_MODELS",
    "APPROVED_OCR_MODEL_DIR_ENTRIES",
    "APPROVED_OCR_NOTICE_FILE",
    "APPROVED_OCR_OFFLINE_ONLY",
    "APPROVED_OCR_RUNTIME",
    "APPROVED_OCR_RUNTIME_DOWNLOADS_ALLOWED",
    "APPROVED_OCR_RUNTIME_MODULES",
    "APPROVED_OCR_RUNTIME_VERSION",
    "QUALIFICATION_BUILD_SWITCHES",
    "QUALIFICATION_BUILD_SWITCH",
    "QUALIFICATION_MARKER_KIND",
    "QUALIFICATION_MARKER_NAME",
    "QUALIFICATION_MARKER_VERSION",
    "RELEASE_QUALIFICATION_BUILD_SWITCH",
]
