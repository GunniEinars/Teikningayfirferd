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


@pytest.fixture(autouse=True)
def _ev15b_text_dump(request, monkeypatch):
    """EV-15B text census: with ``EV15B_TEXT_DUMP=<path>`` append one JSON line per persisted
    finding (rule/category, fingerprint, SHA-256 of each Icelandic text) so a conversion can be
    proven byte-identical on every fixture the suite already exercises. Inactive otherwise."""
    import hashlib
    import json
    import os

    path = os.environ.get("EV15B_TEXT_DUMP")
    if not path:
        yield
        return
    from bim_engine.findings_store import FindingsStore
    from bim_engine.visual_store import VisualStore

    fields = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")

    import re

    volatile = (
        (re.compile(r"[0-9a-f]{12,}"), "#"),                     # content/chain/page ids
        (re.compile(r"pytest-\d+"), "pytest-#"),                  # per-run temp directory
        (re.compile(r"\d{4}-\d{2}-\d{2}[T ][\d:.]+Z?"), "#"),     # timestamps
    )

    def digest(value):
        # Run-volatile tokens (content hashes from PDF creation dates, temp dirs, clocks) are
        # normalised so two runs of the same fixture compare equal; wording is untouched.
        if value is None:
            return None
        text = str(value)
        for pattern, repl in volatile:
            text = pattern.sub(repl, text)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def emit(kind, key, fingerprint, values):
        record = {
            "test": request.node.nodeid, "kind": kind, "key": key, "fingerprint": fingerprint,
            "texts": {name: digest(values.get(name)) for name in fields},
        }
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    original_phase3 = FindingsStore.upsert_finding
    original_visual = VisualStore.upsert_visual_finding

    def phase3(self, run_id, detection_id, rule_set_version, candidate, group_label=None):
        emit("phase3", candidate.rule_id, candidate.fingerprint(),
             {name: getattr(candidate, name, None) for name in fields})
        return original_phase3(self, run_id, detection_id, rule_set_version, candidate, group_label)

    def visual(self, visual_run_id, run_id, **kwargs):
        emit("visual", kwargs.get("category"), kwargs.get("fingerprint"),
             {name: kwargs.get(name) for name in fields})
        return original_visual(self, visual_run_id, run_id, **kwargs)

    # Fixture PDFs saved without ``no_new_id`` get a random trailer /ID, hence random content
    # hashes and page order; make every save reproducible in census mode only.
    import fitz

    original_save = fitz.Document.save

    def reproducible_save(self, *args, **kwargs):
        kwargs.setdefault("no_new_id", True)
        return original_save(self, *args, **kwargs)

    monkeypatch.setattr(fitz.Document, "save", reproducible_save)
    monkeypatch.setattr(FindingsStore, "upsert_finding", phase3)
    monkeypatch.setattr(VisualStore, "upsert_visual_finding", visual)
    yield
