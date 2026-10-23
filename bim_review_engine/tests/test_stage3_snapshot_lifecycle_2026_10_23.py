"""Verified source-snapshot lifecycle regressions (2026-10-23).

The snapshot is the immutable, hash-verified copy used for OCR render/inference.
These tests verify deterministic cleanup, crash-orphan reclamation, active-run
preservation, disk budgets, unowned/linked-path safety and source integrity using
isolated temporary fixtures only.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections import namedtuple
from pathlib import Path

import pytest

import bim_engine.ocr_integration as integration
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import (
    SNAPSHOT_OWNER_MARKER,
    SNAPSHOT_OWNER_KIND,
    SNAPSHOT_ROOT_DIRNAME,
    OcrIntegrationError,
    OcrRuntime,
    _verified_source_snapshot,
    cleanup_stale_snapshot_roots,
)
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import FakeOcrEngine, build_raster_only, seed_pdf_run


class _Engine:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _config(tmp_path: Path, **overrides) -> Config:
    cfg = Config(data_dir=tmp_path / "data", ocr_experimental_enabled=True)
    for key, value in overrides.items():
        setattr(cfg, key, value)
    cfg.ensure_dirs()
    return cfg


def _runtime(cfg: Config, run_id: str = "run-snapshot") -> OcrRuntime:
    return OcrRuntime(
        db=None,  # type: ignore[arg-type]
        config=cfg,
        store=None,  # type: ignore[arg-type]
        engine=_Engine(),
        analysis_run_id=run_id,
    )


def _source(tmp_path: Path, payload: bytes = b"source-bytes-" * 100) -> tuple[Path, str]:
    path = tmp_path / "source.pdf"
    path.write_bytes(payload)
    return path, hashlib.sha256(payload).hexdigest().upper()


def _snapshot_roots(cfg: Config) -> list[Path]:
    base = cfg.data_dir / SNAPSHOT_ROOT_DIRNAME
    if not base.is_dir():
        return []
    return sorted(path for path in base.iterdir() if path.is_dir())


def _marker(root: Path) -> dict:
    return json.loads((root / SNAPSHOT_OWNER_MARKER).read_text(encoding="utf-8"))


def test_normal_completion_removes_own_snapshot_root(tmp_path):
    cfg = _config(tmp_path)
    runtime = _runtime(cfg)
    source, sha = _source(tmp_path)
    snapshot = _verified_source_snapshot(runtime, source, sha)
    root = snapshot.parent
    assert snapshot.is_file()
    assert snapshot.name.startswith("source-")
    assert sha.startswith(snapshot.stem.split("-", 1)[1].upper())
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest().upper() == sha
    marker = _marker(root)
    assert marker["kind"] == SNAPSHOT_OWNER_KIND
    assert marker["analysis_run_id"] == "run-snapshot"
    assert root in _snapshot_roots(cfg)

    runtime.close()
    runtime.close()  # idempotent
    assert not root.exists()
    assert runtime.engine.closed is True
    assert _snapshot_roots(cfg) == []


def test_exception_and_context_exit_release_snapshot_root(tmp_path):
    cfg = _config(tmp_path)
    source, sha = _source(tmp_path)
    runtime = _runtime(cfg)
    root: Path | None = None
    with pytest.raises(RuntimeError):
        with runtime:
            snapshot = _verified_source_snapshot(runtime, source, sha)
            root = snapshot.parent
            raise RuntimeError("simulated cancellation/abort")
    assert root is not None and not root.exists()
    assert _snapshot_roots(cfg) == []


def test_crash_orphan_is_reclaimed_at_next_startup(tmp_path, monkeypatch):
    cfg = _config(tmp_path)
    runtime = _runtime(cfg)
    source, sha = _source(tmp_path)
    snapshot = _verified_source_snapshot(runtime, source, sha)
    root = snapshot.parent
    # Simulate a process that died before close(): the marker remains and the
    # owning pid is treated as gone on this host.
    runtime.snapshot_root = None
    runtime.snapshot_root_id = None
    runtime.snapshots.clear()
    monkeypatch.setattr(integration, "_pid_alive", lambda _pid: False)

    summary = cleanup_stale_snapshot_roots(cfg)
    assert summary["removed"] == 1
    assert summary["preserved_active"] == 0
    assert not root.exists()

    # Idempotent second sweep.
    again = cleanup_stale_snapshot_roots(cfg)
    assert again["removed"] == 0
    assert again["errors"] == 0


def test_active_run_snapshot_is_preserved(tmp_path):
    cfg = _config(tmp_path)
    runtime = _runtime(cfg)
    source, sha = _source(tmp_path)
    snapshot = _verified_source_snapshot(runtime, source, sha)
    root = snapshot.parent
    summary = cleanup_stale_snapshot_roots(cfg)
    assert summary["removed"] == 0
    assert summary["preserved_active"] == 1
    assert root.exists() and snapshot.exists()
    runtime.close()


def test_released_closed_root_is_reclaimed_even_while_pid_is_alive(tmp_path):
    cfg = _config(tmp_path)
    runtime = _runtime(cfg)
    source, sha = _source(tmp_path)
    snapshot = _verified_source_snapshot(runtime, source, sha)
    root = snapshot.parent
    marker = _marker(root)
    marker["released_at"] = "2026-10-23T19:00:00+00:00"
    (root / SNAPSHOT_OWNER_MARKER).write_text(
        json.dumps(marker), encoding="utf-8"
    )
    summary = cleanup_stale_snapshot_roots(cfg)
    assert summary["removed"] == 1
    assert not root.exists()
    runtime.snapshot_root = None
    runtime.snapshot_root_id = None
    runtime.close()


def test_disk_and_byte_budgets_fail_closed(tmp_path, monkeypatch):
    source, sha = _source(tmp_path)

    byte_cfg = _config(tmp_path / "byte", ocr_snapshot_max_bytes=1)
    byte_runtime = _runtime(byte_cfg)
    with pytest.raises(OcrIntegrationError, match="byte budget"):
        _verified_source_snapshot(byte_runtime, source, sha)
    byte_runtime.close()
    assert _snapshot_roots(byte_cfg) == []

    Usage = namedtuple("Usage", "total used free")
    class FakeShutil:
        copyfile = staticmethod(shutil.copyfile)
        disk_usage = staticmethod(lambda _path: Usage(1024, 1024, 0))
    free_cfg = _config(
        tmp_path / "free",
        ocr_snapshot_min_free_bytes=1,
        ocr_snapshot_max_bytes=1024 * 1024,
    )
    free_runtime = _runtime(free_cfg)
    monkeypatch.setattr(integration, "shutil", FakeShutil)
    with pytest.raises(OcrIntegrationError, match="insufficient free disk space"):
        _verified_source_snapshot(free_runtime, source, sha)
    free_runtime.close()
    assert _snapshot_roots(free_cfg) == []


def test_unowned_unexpected_and_linked_paths_are_preserved(tmp_path):
    cfg = _config(tmp_path)
    base = cfg.data_dir / SNAPSHOT_ROOT_DIRNAME
    base.mkdir(parents=True, exist_ok=True)

    # Unowned directory with our valid name but a mismatched marker.
    mismatched = base / ("run-" + "a" * 32)
    mismatched.mkdir()
    (mismatched / SNAPSHOT_OWNER_MARKER).write_text(
        json.dumps(
            {
                "kind": SNAPSHOT_OWNER_KIND,
                "layout_version": 1,
                "root_id": "b" * 32,
                "pid": os.getpid(),
            }
        ),
        encoding="utf-8",
    )

    # Unexpected names and a plain file are never candidates.
    (base / "not-a-snapshot").mkdir()
    (base / "run-not-hex").mkdir()
    (base / ("run-" + "c" * 32)).write_bytes(b"not a directory")
    user_file = base / "user-file.txt"
    user_file.write_text("keep me", encoding="utf-8")

    # Best-effort link fixture; skip if the platform refuses to create one.
    target = base / "user-target"
    target.mkdir()
    link = base / ("run-" + "d" * 32)
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        link = None

    summary = cleanup_stale_snapshot_roots(cfg)
    assert summary["removed"] == 0
    assert summary["errors"] == 0
    assert mismatched.exists()
    assert (base / "not-a-snapshot").exists()
    assert (base / "run-not-hex").exists()
    assert (base / ("run-" + "c" * 32)).exists()
    assert user_file.read_text(encoding="utf-8") == "keep me"
    if link is not None:
        assert summary["preserved_unowned"] >= 1
        assert link.exists()


def test_snapshot_rejects_hash_mismatch_and_source_change(tmp_path, monkeypatch):
    cfg = _config(tmp_path)
    source, sha = _source(tmp_path)
    runtime = _runtime(cfg)
    with pytest.raises(OcrIntegrationError, match="does not match"):
        _verified_source_snapshot(runtime, source, "0" * 64)
    runtime.close()
    assert _snapshot_roots(cfg) == []
    assert not any(
        path.name.startswith("source-")
        for root in _snapshot_roots(cfg)
        for path in root.iterdir()
    )

    # In-place replacement during the copy must be rejected, not attributed to
    # the original registered hash.
    cfg2 = _config(tmp_path / "mutate")
    runtime2 = _runtime(cfg2)
    original_copy = shutil.copyfile

    def mutating_copy(src, dst):
        original_copy(src, dst)
        Path(src).write_bytes(Path(src).read_bytes() + b"%changed")

    monkeypatch.setattr(integration.shutil, "copyfile", mutating_copy)
    with pytest.raises(OcrIntegrationError, match="changed while the OCR snapshot"):
        _verified_source_snapshot(runtime2, source, sha)
    runtime2.close()
    assert _snapshot_roots(cfg2) == []


def test_cancelled_index_run_leaves_no_owned_snapshot(tmp_path):
    pdf = build_raster_only(tmp_path / "A-101.pdf")
    cfg = _config(
        tmp_path,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_region_dpi=150,
    )
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _puid = seed_pdf_run(db, pdf, run_id="run-cancel-snapshot")
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db,
            config=cfg,
            store=OcrStore(db),
            engine=FakeOcrEngine(fill_body=True),
            analysis_run_id=run_id,
        )
        calls = {"n": 0}

        def cancel_check():
            calls["n"] += 1
            return calls["n"] > 2

        outcome = controller.index_run(run_id, cancel_check=cancel_check)
        assert outcome.complete is False
        assert controller._ocr_runtime is None
    assert _snapshot_roots(cfg) == []
