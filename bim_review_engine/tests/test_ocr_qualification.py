"""Stage 1 OCR qualification: safety guards, synthetic ground truth, e2e flow."""

from __future__ import annotations

import importlib
import inspect
import os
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
    """The feature-flagged OCR path must not be wired into V1/V2 in Stage 1."""

    for module_name in (
        "bim_engine.controller",
        "bim_engine.indexing",
        "bim_engine.orchestrator",
        "bim_engine.v2_dev_runtime",
        "bim_engine.cli",
        "bim_engine.detection",
    ):
        module = importlib.import_module(module_name)
        source = inspect.getsource(module)
        assert "ocr_engine" not in source, module_name
        assert "ocr_policy" not in source, module_name
        assert "ocr_store" not in source, module_name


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
