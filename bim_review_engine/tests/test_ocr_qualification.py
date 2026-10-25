"""Stage 1 OCR qualification: safety guards, synthetic ground truth, e2e flow."""

from __future__ import annotations

import importlib
import inspect
import os
import re
from pathlib import Path

import pytest

from _ocr_network import block_python_network
from bim_engine.constants import SCHEMA_VERSION
from bim_engine.ocr_engine import OcrEngine, OcrEngineConfig
from bim_engine.ocr_qualification import (
    _assert_safe_workdir,
    _make_synthetic_image,
    run_qualification,
)


def test_synthetic_image_has_independent_ground_truth(tmp_path):
    path = tmp_path / "synthetic.png"
    truth = _make_synthetic_image(path)
    assert path.is_file()
    assert path.stat().st_size > 0
    assert truth["drawing_id"] == "PRJ-2026-STR-DWG-1042"
    assert truth["revision"] == "C"
    assert truth["short_ids"] == ["A-101", "S-201", "S-202"]
    assert truth["icelandic_label"] == "TEIKNING"
    assert truth["pixels"].shape == (520, 1400, 3)
    assert truth["clip"] == (40.0, 300.0, 544.0, 487.2)


def test_production_workdir_is_refused():
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        pytest.skip("LOCALAPPDATA is not defined")
    with pytest.raises(RuntimeError):
        _assert_safe_workdir(Path(local) / "Teikningayfirferd" / "ocr-test")


def test_qualification_failure_is_reported_not_treated_as_success(tmp_path):
    workdir = tmp_path / "qualification"
    engine = OcrEngine(
        OcrEngineConfig(
            model_dir=tmp_path / "missing-models",
            manifest_path=tmp_path / "missing-models" / "manifest.json",
        )
    )
    report = run_qualification(workdir=workdir, engine=engine)
    assert report["status"] == "failed"
    assert report["errors"]
    assert report["errors"][0]["code"] == "model_manifest_missing"
    assert report["checks"] == {}


def test_default_pipeline_modules_do_not_import_ocr():
    """The feature-flagged OCR path must not be wired into V1/V2 by import.

    Offline Core 1 adds a feature-gated bridge module
    (``ocr_engineering_evidence``) that is imported only inside the
    ``ocr_fusion_enabled`` branch. The boundary therefore checks real module
    imports of the OCR engine/policy/store/runtime rather than an arbitrary
    substring: the bridge's name must not be mistaken for the OCR engine.
    """

    for module_name in (
        "bim_engine.controller",
        "bim_engine.indexing",
        "bim_engine.orchestrator",
        "bim_engine.v2_dev_runtime",
        "bim_engine.cli",
        "bim_engine.detection",
    ):
        module = importlib.import_module(module_name)
        # The default pipeline must not bind an OCR engine/policy/store/runtime
        # at module scope. Offline Core 1's bridge import is feature-gated inside
        # ``index_page`` and does not appear in the module namespace.
        for forbidden in (
            "ocr_engine",
            "ocr_policy",
            "ocr_store",
            "ocr_integration",
            "ocr_engineering_evidence",
        ):
            assert forbidden not in module.__dict__, (module_name, forbidden)

    # The evidence bridge is pure projection/policy. It must not pull in the OCR
    # runtime, engine, store or provider stack.
    bridge = importlib.import_module("bim_engine.ocr_engineering_evidence")
    bridge_source = inspect.getsource(bridge)
    for forbidden in ("ocr_engine", "ocr_integration", "ocr_store", "ocr_policy"):
        assert re.search(
            rf"^\s*(?:from \.{forbidden} import|import {forbidden}\b)",
            bridge_source,
            re.MULTILINE,
        ) is None, forbidden


def test_real_qualification_passes_with_cache_and_no_network(tmp_path):
    pytest.importorskip("rapidocr")
    pytest.importorskip("onnxruntime")
    with block_python_network():
        report = run_qualification(
            workdir=tmp_path / "real-qualification",
        )
    assert report["status"] == "passed", report.get("errors") or report.get("checks")
    # The qualification report must derive the expected schema from the
    # authoritative engine contract, not a hard-coded historical version.
    assert report["schema_version"] == str(SCHEMA_VERSION)
    assert report["ocr"]["line_count"] > 0
    assert "PRJ-2026-STR-DWG-1042" in report["ocr"]["text"]
    assert "A-101" in report["ocr"]["text"]
    assert "S-201" in report["ocr"]["text"]
    assert report["checks"]["provenance_complete"] is True
    assert report["checks"]["cache_hit_on_second_lookup"] is True
    assert report["checks"]["no_duplicate_after_resave"] is True
    assert report["completeness"]["page_status"] == "fully_analyzed"
    assert report["completeness"]["engineering_analysis_status"] == "not_evaluated"
    assert Path(report["db_path"]).is_file()
