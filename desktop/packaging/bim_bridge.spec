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
import os

from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

SPEC_DIR = os.path.abspath(SPECPATH)
REPO_ROOT = os.path.abspath(os.path.join(SPEC_DIR, "..", ".."))
BRIDGE_SCRIPT = os.path.join(REPO_ROOT, "desktop", "bridge", "bim_bridge.py")
ENGINE_PATH = os.path.join(REPO_ROOT, "bim_review_engine")

binaries = []
hiddenimports = ["fitz", "pymupdf"]
binaries += collect_dynamic_libs("pymupdf")
hiddenimports += collect_submodules("bim_engine")

a = Analysis(
    [BRIDGE_SCRIPT],
    pathex=[ENGINE_PATH],
    binaries=binaries,
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pandas",
        "numpy",
        "PIL",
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
    ],
    noarchive=False,
    optimize=0,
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
