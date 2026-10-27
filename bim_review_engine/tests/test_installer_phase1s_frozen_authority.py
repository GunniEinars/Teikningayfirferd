"""Installer Phase 1-S frozen model-directory authority matrix.

Requires an already-built qualified frozen engine:

    $env:BIM_FROZEN_ENGINE = "...\\engine-authorized\\bim_bridge.exe"
    .venv-ocr\\Scripts\\python -m pytest tests\\test_installer_phase1s_frozen_authority.py -q

The test never installs, never touches production data and never calls a
provider.  It is skipped when ``BIM_FROZEN_ENGINE`` is unset.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from tests._core3a_cross_view_fixture import build_cross_view_column_pdf  # noqa: E402
from tests._core3b_revision_fixture import build_revision_column_pdf  # noqa: E402
from tests._offline_core1r_fixture import build_tagged_column_pdf  # noqa: E402

FROZEN = os.environ.get("BIM_FROZEN_ENGINE")
pytestmark = pytest.mark.skipif(
    not FROZEN, reason="BIM_FROZEN_ENGINE is not set (frozen acceptance only)"
)


def _exe() -> Path:
    return Path(str(FROZEN)).resolve()


def _internal(exe: Path) -> Path:
    return exe.parent / "_internal"


def _model_dir(exe: Path) -> Path:
    return _internal(exe) / "bim_engine" / "ocr_models"


def _manifest_path(exe: Path) -> Path:
    return _model_dir(exe) / "manifest.json"


def _clean_env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    for key in (
        "PYTHONPATH",
        "PYTHONHOME",
        "BIM_ENGINE_DIR",
        "BIM_BRIDGE_SCRIPT",
        "BIM_PYTHON",
        "BIM_V2_PRODUCTION",
        "BIM_V2_DEV",
        "BIM_V2_SYNTHETIC_ROOTS",
        "BIM_OCR_EXPERIMENTAL",
        "BIM_OCR_FUSION",
    ):
        env.pop(key, None)
    env["PATH"] = r"C:\Windows\System32;C:\Windows"
    env["DEEPSEEK_API_KEY"] = "sk-synthetic-offline-sentinel-not-a-real-key"
    env["BIM_API_KEY"] = "sk-synthetic-offline-sentinel-not-a-real-key"
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["PIP_NO_INDEX"] = "1"
    env.update(extra)
    return env


def _run(exe: Path, *args: str, env: dict[str, str] | None = None) -> dict:
    proc = subprocess.run(
        [str(exe), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env or _clean_env(),
    )
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    assert lines, f"no stdout: rc={proc.returncode} stderr={proc.stderr[-2000:]}"
    payload = json.loads(lines[-1])
    assert payload.get("ok") is True, payload
    return payload["data"]


def _bridge(exe: Path, data: Path, *args: str, env: dict[str, str] | None = None) -> dict:
    return _run(exe, *args, "--data-dir", str(data), env=env)


def _status(exe: Path, data: Path, *extra: str, env: dict[str, str] | None = None) -> dict:
    return _bridge(
        exe, data, "ocr-status", "--offline-full-review", *extra, env=env
    )


def _scan(exe: Path, data: Path, source: Path) -> str:
    return _bridge(exe, data, "scan", "--source", str(source))["run_id"]


def _pipeline(
    exe: Path,
    data: Path,
    run_id: str,
    step: str,
    *extra: str,
    env: dict[str, str] | None = None,
) -> dict:
    return _bridge(
        exe,
        data,
        "pipeline",
        "--run-id",
        run_id,
        "--step",
        step,
        "--offline-full-review",
        "--offline-ocr",
        *extra,
        env=env,
    )


def _copy_engine(exe: Path, target: Path, *, hardlink: bool = True) -> Path:
    copy = os.link if hardlink else shutil.copy2
    shutil.copytree(exe.parent, target, copy_function=copy)
    return target / exe.name


def _replace_file(path: Path, data: bytes) -> None:
    """Replace a hard-linked fixture file without writing through the base link."""

    try:
        path.unlink()
    except FileNotFoundError:
        pass
    path.write_bytes(data)


def _make_native_pair(root: Path) -> Path:
    source = root / "src"
    source.mkdir(parents=True)
    build_revision_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1", issue="A", size=500
    )
    build_revision_column_pdf(
        source / "b.pdf", number="21031-TC-902-20000-1", issue="B", size=550
    )
    return source


def _make_ocr_pair(root: Path) -> Path:
    source = root / "src"
    source.mkdir(parents=True)
    build_tagged_column_pdf(
        source / "native.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        source / "raster.pdf",
        number="21031-TC-902-20000-1-00-A42",
        size=550,
        raster_width=True,
    )
    for png in source.glob("*.png"):
        png.unlink()
    return source


def _alt_bundle(root: Path, name: str, *, manifest_id: str) -> Path:
    """Copy the approved model bytes with a self-consistent unapproved identity."""

    target = root / name
    (target / "models").mkdir(parents=True)
    source_dir = _model_dir(_exe())
    for model in (source_dir / "models").iterdir():
        try:
            os.link(model, target / "models" / model.name)
        except OSError:
            shutil.copy2(model, target / "models" / model.name)
    for name_ in ("LICENSE-APACHE-2.0.txt", "MODEL_LICENSES.md"):
        shutil.copy2(source_dir / name_, target / name_)
    manifest = json.loads((source_dir / "manifest.json").read_text(encoding="utf-8"))
    manifest["manifest_id"] = manifest_id
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


def _native_pair_still_works(exe: Path, root: Path, *extra: str) -> dict:
    source = _make_native_pair(root)
    data = root / "native-data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    for step in ("extract", "index"):
        _pipeline(exe, data, run_id, step, *extra)
    detection = _pipeline(exe, data, run_id, "detect", *extra)
    ndc = detection["native_dimension_comparison"]
    assert ndc["pairs_admitted"] == 2
    assert ndc["findings_inserted"] == 2
    assert ndc["ocr_observations"] == 0
    return detection


def _ocr_run_count(data: Path) -> int:
    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        return int(db.execute("SELECT COUNT(*) FROM ocr_runs").fetchone()[0])
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Positive control
# ---------------------------------------------------------------------------


def test_approved_bundled_directory_loads_and_persists_model_provenance(tmp_path):
    exe = _exe()
    approved_dir = _model_dir(exe)
    status = _status(exe, tmp_path / "probe")
    assert status["available"] is True
    assert status["qualification_authorized"] is True
    assert status["models_verified"] is True
    assert status["model_dir_authorized"] is True
    assert status["model_dir"] == str(approved_dir)
    assert Path(status["doctor"]["model_dir"]).resolve() == approved_dir.resolve()
    assert status["doctor"]["manifest_id"] == "ppocrv6-small-onnx-rapidocr-3.10.0"

    source = _make_ocr_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    _pipeline(exe, data, run_id, "extract")
    index = _pipeline(exe, data, run_id, "index")
    assert index["analysis_coverage"]["ocr_completed_pages"] >= 1
    detection = _pipeline(exe, data, run_id, "detect")
    assert detection["native_dimension_comparison"]["ocr_assisted_findings"] >= 1

    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        rows = list(
            db.execute(
                "SELECT engine, manifest_id, model_sha256 FROM ocr_runs "
                "WHERE analysis_run_id = ?",
                (run_id,),
            )
        )
        assert rows
        assert all(row[1] == "ppocrv6-small-onnx-rapidocr-3.10.0" for row in rows)
        assert all(row[2] == "8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179" for row in rows)
        events = [
            row[0]
            for row in db.execute(
                "SELECT detail FROM run_events WHERE run_id=? AND kind=?",
                (run_id, "ocr_model_authority"),
            )
        ]
        assert len(events) == 1
        provenance = json.loads(events[0])
        assert Path(provenance["model_dir"]).resolve() == approved_dir.resolve()
        assert provenance["manifest_id"] == "ppocrv6-small-onnx-rapidocr-3.10.0"
        assert provenance["composite_model_sha256"] == "8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179"
        assert provenance["marker_sha256"]
    finally:
        db.close()


def test_explicit_exact_approved_path_is_accepted(tmp_path):
    exe = _exe()
    approved_dir = _model_dir(exe)
    status = _status(exe, tmp_path / "probe", "--ocr-model-dir", str(approved_dir))
    assert status["available"] is True
    assert status["model_dir_authorized"] is True
    assert status["model_dir"] == str(approved_dir)
    assert Path(status["doctor"]["model_dir"]).resolve() == approved_dir.resolve()

    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, _make_ocr_pair(tmp_path))
    _pipeline(exe, data, run_id, "extract", "--ocr-model-dir", str(approved_dir))
    index = _pipeline(exe, data, run_id, "index", "--ocr-model-dir", str(approved_dir))
    assert index["analysis_coverage"]["ocr_completed_pages"] >= 1
    detection = _pipeline(exe, data, run_id, "detect", "--ocr-model-dir", str(approved_dir))
    assert detection["native_dimension_comparison"]["ocr_observations"] >= 1
    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        texts = [
            row[0]
            for row in db.execute(
                "SELECT raw_text FROM ocr_lines WHERE page_uid IN "
                "(SELECT page_uid FROM run_pages WHERE run_id=?)",
                (run_id,),
            )
        ]
        assert "550" in texts
        provenance = [
            json.loads(row[0])
            for row in db.execute(
                "SELECT detail FROM run_events WHERE run_id=? AND kind=?",
                (run_id, "ocr_model_authority"),
            )
        ]
        assert provenance
        assert Path(provenance[0]["model_dir"]).resolve() == approved_dir.resolve()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Alternate payloads
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name,manifest_id",
    [
        ("alt-good", "unapproved-alt-good"),
        ("alt-same-bytes-other-identity", "unapproved-same-bytes"),
    ],
)
def test_alternate_self_consistent_bundle_is_refused_before_inference(
    tmp_path, name, manifest_id
):
    exe = _exe()
    alt = _alt_bundle(tmp_path, name, manifest_id=manifest_id)
    assert not (alt / "QUALIFICATION_AUTHORIZED").exists()
    status = _status(exe, tmp_path / "probe", "--ocr-model-dir", str(alt))
    assert status["available"] is False
    assert status["models_verified"] is False
    assert status["backend_available"] is False
    assert status["model_dir_authorized"] is False
    assert status["qualification"]["code"] == "ocr_qualification_model_dir_unapproved"
    assert "ocr_qualification_model_dir_unapproved" in status["reason"]

    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, _make_ocr_pair(tmp_path))
    _pipeline(exe, data, run_id, "extract", "--ocr-model-dir", str(alt))
    index = _pipeline(exe, data, run_id, "index", "--ocr-model-dir", str(alt))
    detection = _pipeline(exe, data, run_id, "detect", "--ocr-model-dir", str(alt))
    assert _ocr_run_count(data) == 0
    assert index["analysis_coverage"]["ocr_completed_pages"] == 0
    limitations = " ".join(index["analysis_coverage"]["limitations"])
    assert "ocr_qualification_model_dir_unapproved" in limitations
    assert detection["native_dimension_comparison"]["ocr_observations"] == 0
    # The native pair is independent of the refused OCR bundle.
    _native_pair_still_works(exe, tmp_path / "native", "--ocr-model-dir", str(alt))


def test_alternate_invalid_model_bytes_are_refused_before_inference(tmp_path):
    exe = _exe()
    alt = _alt_bundle(tmp_path, "alt-bogus", manifest_id="unapproved-alt-bogus")
    det = alt / "models" / "PP-OCRv6_det_small.onnx"
    _replace_file(det, b"not-an-onnx-model" * 1024)
    manifest = json.loads((alt / "manifest.json").read_text(encoding="utf-8"))
    import hashlib

    manifest["models"]["det"]["sha256"] = hashlib.sha256(det.read_bytes()).hexdigest().upper()
    manifest["models"]["det"]["size_bytes"] = det.stat().st_size
    (alt / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    status = _status(exe, tmp_path / "probe", "--ocr-model-dir", str(alt))
    assert status["available"] is False
    assert status["model_dir_authorized"] is False
    assert status["qualification"]["code"] == "ocr_qualification_model_dir_unapproved"

    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, _make_ocr_pair(tmp_path))
    _pipeline(exe, data, run_id, "extract", "--ocr-model-dir", str(alt))
    index = _pipeline(exe, data, run_id, "index", "--ocr-model-dir", str(alt))
    assert _ocr_run_count(data) == 0
    limitations = " ".join(index["analysis_coverage"]["limitations"])
    assert "ocr_qualification_model_dir_unapproved" in limitations


def test_relative_traversal_and_link_overrides_are_refused(tmp_path):
    exe = _exe()
    approved_dir = _model_dir(exe)
    cases: list[tuple[str, str]] = [
        ("relative", "ocr_models"),
        ("traversal", str(approved_dir) + r"\..\ocr_models"),
    ]
    junction = tmp_path / "junction-approved"
    if _make_junction(junction, approved_dir):
        cases.append(("junction", str(junction)))
    link = tmp_path / "symlink-approved"
    try:
        os.symlink(approved_dir, link, target_is_directory=True)
        cases.append(("symlink", str(link)))
    except (OSError, NotImplementedError):
        pass
    for label, value in cases:
        status = _status(exe, tmp_path / f"probe-{label}", "--ocr-model-dir", value)
        assert status["available"] is False, label
        assert status["model_dir_authorized"] is False, label
        assert status["qualification"]["code"] == "ocr_qualification_path_escape", (
            label,
            status["qualification"],
        )
    assert cases, "no link/junction fixture could be created"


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


# ---------------------------------------------------------------------------
# Bundled payload defects (no override)
# ---------------------------------------------------------------------------


def test_missing_bundled_model_is_refused_and_native_analysis_is_preserved(tmp_path):
    exe = _copy_engine(_exe(), tmp_path / "missing-model")
    det = _model_dir(exe) / "models" / "PP-OCRv6_det_small.onnx"
    _replace_file(det, b"")
    status = _status(exe, tmp_path / "probe")
    assert status["available"] is False
    assert status["models_verified"] is False
    assert status["model_dir_authorized"] is False
    assert status["qualification"]["code"] in {
        "ocr_qualification_model_mismatch",
        "ocr_qualification_model_missing",
    }
    _native_pair_still_works(exe, tmp_path / "native")


def test_corrupted_bundled_model_is_refused_before_inference(tmp_path):
    exe = _copy_engine(_exe(), tmp_path / "corrupt-model")
    det = _model_dir(exe) / "models" / "PP-OCRv6_det_small.onnx"
    original = det.stat().st_size
    _replace_file(det, b"Z" * original)
    status = _status(exe, tmp_path / "probe")
    assert status["available"] is False
    assert status["models_verified"] is False
    assert status["qualification"]["code"] == "ocr_qualification_model_mismatch"

    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, _make_ocr_pair(tmp_path))
    _pipeline(exe, data, run_id, "extract")
    index = _pipeline(exe, data, run_id, "index")
    assert _ocr_run_count(data) == 0
    assert "ocr_qualification_model_mismatch" in " ".join(
        index["analysis_coverage"]["limitations"]
    )


def test_empty_or_forged_marker_is_refused_and_native_analysis_is_preserved(tmp_path):
    for label, payload in (("empty", b""), ("forged", b'{"kind":"forged"}')):
        exe = _copy_engine(_exe(), tmp_path / f"marker-{label}")
        marker = _model_dir(exe) / "QUALIFICATION_AUTHORIZED"
        _replace_file(marker, payload)
        status = _status(exe, tmp_path / f"probe-{label}")
        assert status["available"] is False
        assert status["qualification"]["code"] == "ocr_qualification_marker_invalid"
        _native_pair_still_works(exe, tmp_path / f"native-{label}")


# ---------------------------------------------------------------------------
# Repeated work, Core 3A/3B, V2
# ---------------------------------------------------------------------------


def test_repeated_full_review_does_not_duplicate_ocr_work_or_findings(tmp_path):
    exe = _exe()
    source = _make_ocr_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    _pipeline(exe, data, run_id, "extract")
    _pipeline(exe, data, run_id, "index")
    first = _pipeline(exe, data, run_id, "detect")
    second_index = _pipeline(exe, data, run_id, "index")
    second = _pipeline(exe, data, run_id, "detect")
    assert first["native_dimension_comparison"]["ocr_assisted_findings"] >= 1
    assert second["native_dimension_comparison"]["findings_inserted"] == 0
    assert second["native_dimension_comparison"]["duplicate_findings_avoided"] >= 1
    assert second_index["analysis_coverage"]["ocr_completed_pages"] >= 1
    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        assert db.execute(
            "SELECT COUNT(*) FROM ocr_runs WHERE analysis_run_id=?", (run_id,)
        ).fetchone()[0] >= 1
        texts = [
            row[0]
            for row in db.execute(
                "SELECT raw_text FROM ocr_lines WHERE page_uid IN "
                "(SELECT page_uid FROM run_pages WHERE run_id=?)",
                (run_id,),
            )
        ]
        assert "550" in texts
    finally:
        db.close()


def test_core3a_cross_view_comparison_survives_an_ocr_refusal(tmp_path):
    exe = _exe()
    alt = _alt_bundle(tmp_path, "alt-core3a", manifest_id="unapproved-core3a")
    source = tmp_path / "src"
    source.mkdir()
    build_cross_view_column_pdf(
        source / "cross.pdf",
        number="21031-TC-902-20000-1-00-A41",
        size_a=500,
        size_b=550,
    )
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    for step in ("extract", "index"):
        _pipeline(exe, data, run_id, step, "--ocr-model-dir", str(alt))
    detection = _pipeline(exe, data, run_id, "detect", "--ocr-model-dir", str(alt))
    ndc = detection["native_dimension_comparison"]
    assert ndc["cross_view_status"] == "completed"
    assert ndc["cross_view_different_comparisons"] == 2
    assert ndc["cross_view_findings_inserted"] == 2
    assert ndc["ocr_observations"] == 0
    assert _ocr_run_count(data) == 0


def test_core3b_cross_revision_comparison_survives_an_ocr_refusal(tmp_path):
    exe = _exe()
    alt = _alt_bundle(tmp_path, "alt-core3b", manifest_id="unapproved-core3b")
    detection = _native_pair_still_works(
        exe, tmp_path, "--ocr-model-dir", str(alt)
    )
    assert detection["native_dimension_comparison"]["pairs_admitted"] == 2
    assert detection["native_dimension_comparison"]["findings_inserted"] == 2


def test_offline_v2_after_ocr_refusal_has_no_provider_fallback(tmp_path):
    exe = _exe()
    alt = _alt_bundle(tmp_path, "alt-v2", manifest_id="unapproved-v2")
    source = _make_native_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    for step in ("extract", "index"):
        _pipeline(exe, data, run_id, step, "--ocr-model-dir", str(alt))
    _pipeline(exe, data, run_id, "detect", "--ocr-model-dir", str(alt))
    env = _clean_env(
        BIM_V2_DEV="1",
        BIM_V2_SYNTHETIC_ROOTS=str(tmp_path),
    )
    result = _bridge(
        exe,
        data,
        "v2-dev-run",
        "--run-id",
        run_id,
        "--no-provider",
        env=env,
    )
    assert result["provider_requests"] == 0
    assert result["provider_live"] is False
    assert int(result.get("visual_model_responses", 0)) == 0
    assert int(db_visual_responses(data)) == 0


def db_visual_responses(data: Path) -> int:
    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        return int(
            db.execute("SELECT COUNT(*) FROM visual_model_responses").fetchone()[0]
        )
    finally:
        db.close()


def test_native_only_engine_refuses_a_full_approved_model_override(tmp_path):
    exe = _exe()
    if (_model_dir(exe) / "QUALIFICATION_AUTHORIZED").is_file():
        pytest.skip("qualified OCR engine; native-only probe requires a native build")
    source_models = Path(__file__).resolve().parents[1] / "bim_engine" / "ocr_models"
    assert (source_models / "manifest.json").is_file()
    approved_copy = tmp_path / "approved-copy"
    shutil.copytree(source_models, approved_copy)
    status = _status(
        exe,
        tmp_path / "probe",
        "--ocr-model-dir",
        str(approved_copy),
        env=_clean_env(BIM_OCR_EXPERIMENTAL="1", BIM_OCR_FUSION="1"),
    )
    assert status["available"] is False
    assert status["qualification_authorized"] is False
    assert "frozen_build_ocr_not_qualified" in status["reason"]
