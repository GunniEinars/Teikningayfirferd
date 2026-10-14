"""Shared fixtures for the engine test suite."""

from __future__ import annotations

import pytest

from bim_engine.config import Config
from bim_engine.controller import ProcessingController
from bim_engine.storage import Database


@pytest.fixture
def make_config(tmp_path):
    def _make(source=None, min_native_text_chars: int = 20) -> Config:
        cfg = Config(
            data_dir=tmp_path / "data",
            source_root=source,
            min_native_text_chars=min_native_text_chars,
        )
        cfg.ensure_dirs()
        return cfg

    return _make


@pytest.fixture
def controller_factory(make_config):
    """Return (controller, db, config) wired to a temp database."""

    def _make(source=None, min_native_text_chars: int = 20):
        cfg = make_config(source=source, min_native_text_chars=min_native_text_chars)
        db = Database(cfg.db_path)
        db.init_schema()
        return ProcessingController(db, cfg), db, cfg

    return _make
