# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the bundled Teikningayfirferð analysis engine.

Frozen as a self-contained *onedir* bundle (private CPython 3.12 + PyMuPDF +
sqlite3 + TLS) so the installed application needs no system Python, no pip, no
Node.js and no repository. Paths are derived from ``SPECPATH`` so the build is
reproducible from any working directory.

Built by ``build_release.ps1``; the resulting ``bim_bridge/`` directory is staged
into ``desktop/src-tauri/engine/`` and bundled by Tauri as the ``engine``
resource.
"""
import glob
import hashlib
import importlib.metadata
import json
import os

import shapely
from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

SPEC_DIR = os.path.abspath(SPECPATH)
REPO_ROOT = os.path.abspath(os.path.join(SPEC_DIR, "..", ".."))
BRIDGE_SCRIPT = os.path.join(REPO_ROOT, "desktop", "bridge", "bim_bridge.py")
ENGINE_PATH = os.path.join(REPO_ROOT, "bim_review_engine")
OCR_MODEL_DIR = os.path.join(ENGINE_PATH, "bim_engine", "ocr_models")
OCR_MARKER = os.path.join(OCR_MODEL_DIR, "QUALIFICATION_AUTHORIZED")
NOTICE_FILE = os.path.join(REPO_ROOT, "THIRD_PARTY_NOTICES.md")
LOGO_FILE = os.path.join(
    ENGINE_PATH, "bim_engine", "assets", "verkis-logo.png"
)
QUALIFICATION_FILE = os.path.join(
    ENGINE_PATH, "bim_engine", "assets", "generalization_5_qualification.json"
)
PRESENTATION_FILE = os.path.join(
    REPO_ROOT, "desktop", "src", "presentation_is.json"
)
# OCR is collected only for an explicit qualification/OCR packaging request.
# The ordinary native engine (and every existing release) stays unchanged.
OCR_PACKAGING = os.environ.get("BIM_OCR_PACKAGING", "").strip().lower() in {
    "1", "true", "yes", "on",
}
# These packages belong to the offline OCR stack. In a native-only build they
# are excluded explicitly so the result does not depend on what happens to be
# installed in the freeze interpreter. OCR-only binaries/data are separately
# checked below and again by the post-freeze package-boundary guard.
OCR_RUNTIME_PACKAGES = [
    "rapidocr",
    "onnxruntime",
    "cv2",
    "PIL",
    "pyclipper",
    "omegaconf",
    "yaml",
    "colorlog",
    "tqdm",
    "networkx",
    "tabulate",
    "flatbuffers",
    "requests",
    "urllib3",
    "certifi",
    "charset_normalizer",
    "idna",
    "six",
]
for _required in (LOGO_FILE, PRESENTATION_FILE, QUALIFICATION_FILE):
    if not os.path.isfile(_required):
        raise SystemExit(
            "Required branded release resource is missing: %s" % _required
        )

binaries = []
hiddenimports = ["fitz", "pymupdf", "numpy", "shapely"]
binaries += collect_dynamic_libs("pymupdf")
binaries += collect_dynamic_libs("shapely")
# Shapely 2.2's Windows wheel stores GEOS in a sibling ``shapely.libs`` directory.
# ``collect_dynamic_libs("shapely")`` does not include those DLLs, so collect
# them explicitly; otherwise the frozen engine imports but cannot create GEOS
# geometries.
SHAPELY_LIBS = os.path.abspath(
    os.path.join(os.path.dirname(shapely.__file__), "..", "shapely.libs")
)
if os.path.isdir(SHAPELY_LIBS):
    binaries += [
        (path, "shapely.libs")
        for path in glob.glob(os.path.join(SHAPELY_LIBS, "*.dll"))
    ]
hiddenimports += collect_submodules("shapely")
hiddenimports += collect_submodules("bim_engine")

if OCR_PACKAGING:
    # Fail closed when an OCR build environment is incomplete or its pinned
    # models are not the exact files the engine will verify at runtime.
    for _module in ("rapidocr", "onnxruntime", "cv2", "PIL"):
        try:
            __import__(_module)
        except ImportError as _exc:
            raise SystemExit(
                "OCR packaging requested (BIM_OCR_PACKAGING=1) but %s is "
                "not importable in the freeze environment: %s"
                % (_module, _exc)
            )
    if os.path.isfile(OCR_MARKER):
        raise SystemExit(
            "Refusing to bundle an OCR qualification marker from the source "
            "tree. The marker may only be written into the staged qualification "
            "engine by the explicit build switch."
        )
    # The freeze environment must match requirements-ocr.txt exactly. A
    # drifted dependency is refused before any binary is produced.
    _requirements_path = os.path.join(ENGINE_PATH, "requirements-ocr.txt")
    if not os.path.isfile(_requirements_path):
        raise SystemExit("OCR requirements lock is missing: %s" % _requirements_path)
    with open(_requirements_path, "r", encoding="utf-8") as _handle:
        for _line in _handle:
            _line = _line.split("#", 1)[0].strip()
            if "==" not in _line:
                continue
            _name, _version = (part.strip() for part in _line.split("==", 1))
            try:
                _installed = importlib.metadata.version(_name)
            except importlib.metadata.PackageNotFoundError:
                raise SystemExit(
                    "OCR packaging requires the pinned package %s==%s, but it "
                    "is not installed in the freeze environment."
                    % (_name, _version)
                )
            if _installed != _version:
                raise SystemExit(
                    "OCR packaging dependency drift: %s==%s is installed, but "
                    "the pinned lock requires %s."
                    % (_name, _installed, _version)
                )
    _manifest_path = os.path.join(OCR_MODEL_DIR, "manifest.json")
    if not os.path.isfile(_manifest_path):
        raise SystemExit("OCR model manifest is missing: %s" % _manifest_path)
    with open(_manifest_path, "r", encoding="utf-8") as _handle:
        _manifest = json.load(_handle)
    for _key, _spec in sorted(_manifest["models"].items()):
        _path = os.path.join(OCR_MODEL_DIR, _spec["file"])
        if not os.path.isfile(_path):
            raise SystemExit("Pinned OCR model is missing: %s" % _path)
        if os.path.getsize(_path) != int(_spec["size_bytes"]):
            raise SystemExit("Pinned OCR model size mismatch: %s" % _path)
        _digest = hashlib.sha256()
        with open(_path, "rb") as _handle:
            for _chunk in iter(lambda: _handle.read(1024 * 1024), b""):
                _digest.update(_chunk)
        if _digest.hexdigest().upper() != str(_spec["sha256"]).upper():
            raise SystemExit("Pinned OCR model SHA-256 mismatch: %s" % _path)
    for _required in (
        os.path.join(OCR_MODEL_DIR, "LICENSE-APACHE-2.0.txt"),
        os.path.join(OCR_MODEL_DIR, "MODEL_LICENSES.md"),
    ):
        if not os.path.isfile(_required):
            raise SystemExit("OCR model licence/notice is missing: %s" % _required)

    # Only the ONNX Runtime CPU backend is supported. Do not collect the
    # optional PyTorch/OpenVINO/Paddle/TensorRT/MNN engine adapters.
    hiddenimports += collect_submodules(
        "rapidocr",
        filter=lambda name: not any(
            part in name
            for part in (".pytorch", ".openvino", ".paddle", ".tensorrt", ".mnn")
        ),
    )
    hiddenimports += [
        "onnxruntime",
        "onnxruntime.capi",
        "onnxruntime.capi._pybind_state",
        "onnxruntime.capi.onnxruntime_pybind11_state",
        "cv2",
        "PIL",
        "PIL.Image",
    ]
    binaries += collect_dynamic_libs("onnxruntime")
    binaries += collect_dynamic_libs("cv2")
    # RapidOCR's wheel carries its own copy of the same three ONNX files. The
    # engine's verified copy is bundled explicitly below; collect only the
    # RapidOCR configuration YAML so the model payload is not duplicated.
    datas_ocr = collect_data_files(
        "rapidocr",
        includes=["**/*.yaml", "**/*.yml"],
        excludes=["models"],
    )
    datas_ocr.append((OCR_MODEL_DIR, "bim_engine/ocr_models"))
else:
    datas_ocr = []

datas = [(NOTICE_FILE, ".")] if os.path.isfile(NOTICE_FILE) else []
# Authentic Verkís branding and the shared Icelandic presentation contract.
datas.append((LOGO_FILE, "bim_engine/assets"))
datas.append((PRESENTATION_FILE, "bim_engine"))
# The sanitized G5 in-app qualification task package (neutral questions,
# evidence anchors and provenance only; never a drawing payload).
datas.append((QUALIFICATION_FILE, "bim_engine/assets"))
datas += datas_ocr

_excludes = [
    "pandas",
    "lxml",
    "cryptography",
    "pdfplumber",
    "pdfminer",
    "pdf2image",
    "pytesseract",
    "pypdfium2",
    "tkinter",
    "matplotlib",
    "scipy",
    "pytest",
]
if not OCR_PACKAGING:
    _excludes += OCR_RUNTIME_PACKAGES

a = Analysis(
    [BRIDGE_SCRIPT],
    pathex=[ENGINE_PATH],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_excludes,
    noarchive=False,
    optimize=0,
)

# Explicit package-boundary assertion independent of PyInstaller's import
# analysis. A native-only build must not contain an OCR runtime package, model
# payload or OCR configuration, even when the freeze interpreter has them.
if not OCR_PACKAGING:
    _forbidden_roots = {name.lower() for name in OCR_RUNTIME_PACKAGES}
    _forbidden_names = {"ocr_models", "qualification_authorized"}

    def _toc_leaks(toc, label):
        leaks = []
        for entry in toc:
            if not isinstance(entry, (tuple, list)) or not entry:
                continue
            name = str(entry[0]).replace("\\", "/")
            lowered = name.lower()
            parts = [part for part in lowered.split("/") if part]
            if any(part in _forbidden_roots for part in parts):
                leaks.append("%s:%s" % (label, name))
            elif "ocr_models" in parts:
                leaks.append("%s:%s" % (label, name))
            elif lowered.rsplit("/", 1)[-1] in _forbidden_names:
                leaks.append("%s:%s" % (label, name))
            elif lowered.endswith(".onnx"):
                leaks.append("%s:%s" % (label, name))
            elif lowered.endswith("default_models.yaml"):
                leaks.append("%s:%s" % (label, name))
        return leaks

    _leaks = []
    _leaks += _toc_leaks(a.pure, "pure")
    _leaks += _toc_leaks(a.binaries, "binaries")
    _leaks += _toc_leaks(a.datas, "datas")
    if _leaks:
        raise SystemExit(
            "Refusing native-only freeze: OCR runtime/model resources were "
            "collected despite BIM_OCR_PACKAGING being off: %s"
            % ", ".join(sorted(_leaks))
        )
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="bim_bridge",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="bim_bridge",
)
