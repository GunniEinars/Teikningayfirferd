"""Stage 1 OCR storage tests: additive v14, idempotency, cache and recovery."""

from __future__ import annotations

import json

import pytest

from bim_engine.constants import SCHEMA_VERSION
from bim_engine.extraction import PdfInfo
from bim_engine.ocr_engine import OcrLine, OcrResult
from bim_engine.ocr_evidence import (
    ENGINEERING_NOT_EVALUATED,
    OBSERVED,
    PAGE_FULLY_ANALYZED,
    PAGE_UNREAD,
    make_observation_id,
)
from bim_engine.ocr_store import (
    OCR_RUN_INTERRUPTED,
    OcrStore,
    OcrStoreError,
    ocr_cache_key,
    region_id_for,
)
from bim_engine.storage import Database

SHA = "a" * 64
PAGE = "p" * 64
REGION_KEY = "title-block"
CLIP = (900.0, 50.0, 1150.0, 350.0)
BBOX = CLIP


def _seed(db: Database) -> None:
    info = PdfInfo(
        valid=True,
        page_count=1,
        metadata={"format": "PDF 1.4"},
        is_pdf=True,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(SHA, 1234, info, "valid")
    db.ensure_page(PAGE, SHA, 0)


def _line(text: str = "DWG NO A-101", index: int = 0) -> OcrLine:
    return OcrLine(
        raw_text=text,
        normalized_text=text,
        polygon=((10.0, 20.0), (110.0, 20.0), (110.0, 40.0), (10.0, 40.0)),
        bbox=(10.0, 20.0, 110.0, 40.0),
        pixel_polygon=((20.0, 40.0), (220.0, 40.0), (220.0, 80.0), (20.0, 80.0)),
        confidence=0.95,
        line_index=index,
        orientation=0,
        region_id=region_id_for(PAGE, REGION_KEY),
    )


def _result(text: str | None = "DWG NO A-101") -> OcrResult:
    lines = (_line(text),) if text is not None else ()
    return OcrResult(
        region_id=region_id_for(PAGE, REGION_KEY),
        page_uid=PAGE,
        source_file_sha256=SHA,
        render_id="render-1",
        lines=lines,
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
        model_sha256="f" * 64,
        model_id="PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        elapsed_ms=123.4,
        image_width=500,
        image_height=600,
        rotation=0,
        status="completed" if lines else "empty",
    )


def _store(db: Database):
    return OcrStore(db)


def _start(db: Database) -> tuple[OcrStore, str, str]:
    store = _store(db)
    run_id = store.start_run(
        page_uid=PAGE,
        source_file_sha256=SHA,
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
        model_sha256="f" * 64,
    )
    region_id = store.upsert_region(
        run_id=run_id,
        page_uid=PAGE,
        source_file_sha256=SHA,
        region_key=REGION_KEY,
        role="title_block",
        clip=CLIP,
        bbox=BBOX,
        rotation=0,
        dpi=200.0,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="render-1",
    )
    return store, run_id, region_id


def _key(**overrides):
    values = dict(
        source_file_sha256=SHA,
        page_uid=PAGE,
        region_key=REGION_KEY,
        bbox=BBOX,
        rotation=0,
        dpi=200.0,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        engine="rapidocr",
        engine_version="3.10.0",
        manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
        model_sha256="f" * 64,
        params_hash="threads=4",
        render_id="render-1",
    )
    values.update(overrides)
    return ocr_cache_key(**values)


def test_fresh_database_has_v15_tables(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION) == "18"
        tables = {
            row[0]
            for row in db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {
            "ocr_runs",
            "ocr_regions",
            "ocr_lines",
            "ocr_hypotheses",
            "ocr_cache",
            "analysis_completeness",
            "analysis_run_completeness",
        }.issubset(tables)
        assert db.integrity_check() == "ok"
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_cache_key_is_stable_and_every_input_invalidates():
    base = _key()
    assert base == _key()
    for field, value in (
        ("source_file_sha256", "b" * 64),
        ("page_uid", "q" * 64),
        ("region_key", "notes"),
        ("bbox", (901.0, 50.0, 1150.0, 350.0)),
        ("rotation", 90),
        ("dpi", 300.0),
        ("preprocessing", "adaptive_contrast"),
        ("preprocessing_version", "ocr-preprocess-2"),
        ("engine_version", "3.10.1"),
        ("manifest_id", "other-manifest"),
        ("model_sha256", "e" * 64),
        ("params_hash", "threads=8"),
        ("render_id", "render-2"),
    ):
        assert _key(**{field: value}) != base, field


def test_cache_roundtrip_and_hit_count(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        result = _result()
        key = _key()
        assert store.cache_get(key) is None
        store.cache_put(
            key,
            result,
            source_file_sha256=SHA,
            page_uid=PAGE,
            region_key=REGION_KEY,
            bbox=BBOX,
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="ocr-preprocess-1",
            engine="rapidocr",
            engine_version="3.10.0",
            manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
            model_sha256="f" * 64,
            params_hash="threads=4",
        )
        first = store.cache_get(key)
        assert first is not None
        assert first.result.text == "DWG NO A-101"
        assert first.hit_count == 1
        second = store.cache_get(key)
        assert second is not None
        assert second.hit_count == 2


def test_cache_corruption_fails_closed(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, _, _ = _start(db)
        key = _key()
        store.cache_put(
            key,
            _result(),
            source_file_sha256=SHA,
            page_uid=PAGE,
            region_key=REGION_KEY,
            bbox=BBOX,
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="ocr-preprocess-1",
            engine="rapidocr",
            engine_version="3.10.0",
            manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
            model_sha256="f" * 64,
        )
        with db.transaction() as cur:
            cur.execute(
                "UPDATE ocr_cache SET result_json = ? WHERE cache_key = ?",
                ('{"tampered":true}', key),
            )
        with pytest.raises(OcrStoreError):
            store.cache_get(key)


def test_save_result_is_idempotent_and_provenance_complete(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        result = _result()
        store.save_result(run_id, result, region_key=REGION_KEY, role="title_block")
        store.save_result(run_id, result, region_key=REGION_KEY, role="title_block")
        rows = store.get_lines(region_id)
        assert len(rows) == 1
        assert rows[0]["raw_text"] == "DWG NO A-101"
        assert rows[0]["engine"] == "rapidocr"
        assert rows[0]["engine_version"] == "3.10.0"
        assert rows[0]["model_id"]
        assert rows[0]["model_sha256"] == "f" * 64
        assert rows[0]["manifest_id"]
        assert rows[0]["status"] == OBSERVED
        assert json.loads(rows[0]["bbox_json"]) == [10.0, 20.0, 110.0, 40.0]


def test_blank_result_is_unread_not_fully_analyzed(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        store.save_result(run_id, _result(None), region_key=REGION_KEY, role="title_block")
        completeness = store.recompute_completeness(
            page_uid=PAGE,
            source_file_sha256=SHA,
            native_complete=False,
            ocr_required=True,
        )
        assert completeness.page_status == PAGE_UNREAD
        assert completeness.regions_unread == 1
        assert completeness.ocr_complete is False
        assert completeness.engineering_analysis_status == ENGINEERING_NOT_EVALUATED
        assert any("no text" in reason for reason in completeness.reasons)


def test_successful_ocr_reads_page_but_engineering_is_not_evaluated(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        store.save_result(run_id, _result(), region_key=REGION_KEY, role="title_block")
        completeness = store.recompute_completeness(
            page_uid=PAGE,
            source_file_sha256=SHA,
            native_complete=False,
            ocr_required=True,
        )
        assert completeness.page_status == PAGE_FULLY_ANALYZED
        assert completeness.ocr_complete is True
        assert completeness.engineering_analysis_status == ENGINEERING_NOT_EVALUATED
        assert store.get_completeness(PAGE) == completeness


def test_cache_survives_restart(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, _, _ = _start(db)
        key = _key()
        store.cache_put(
            key,
            _result(),
            source_file_sha256=SHA,
            page_uid=PAGE,
            region_key=REGION_KEY,
            bbox=BBOX,
            rotation=0,
            dpi=200.0,
            preprocessing="none",
            preprocessing_version="ocr-preprocess-1",
            engine="rapidocr",
            engine_version="3.10.0",
            manifest_id="ppocrv6-small-onnx-rapidocr-3.10.0",
            model_sha256="f" * 64,
        )
    with Database(cfg.db_path) as db:
        db.init_schema()
        hit = OcrStore(db).cache_get(key)
        assert hit is not None
        assert hit.result.text == "DWG NO A-101"


def test_interrupted_work_is_recovered_to_pending_not_completed(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        store.mark_region(region_id, status="running")
        counts = store.recover_interrupted()
        assert counts == {"runs": 1, "regions": 1}
        run = store.get_run(run_id)
        assert run["status"] == OCR_RUN_INTERRUPTED
        assert run["completed_at"] is not None
        region = db.conn.execute(
            "SELECT status FROM ocr_regions WHERE region_id = ?", (region_id,)
        ).fetchone()
        assert region["status"] == "pending"
        completeness = store.recompute_completeness(
            page_uid=PAGE,
            source_file_sha256=SHA,
            native_complete=False,
            ocr_required=True,
        )
        assert completeness.page_status == PAGE_UNREAD
        assert completeness.regions_unread == 1


def test_resume_does_not_duplicate_observations(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        result = _result()
        store.save_result(run_id, result, region_key=REGION_KEY, role="title_block")
        before = len(store.get_observations(region_id=region_id))
        store.recover_interrupted()
        store.save_result(run_id, result, region_key=REGION_KEY, role="title_block")
        after = len(store.get_observations(region_id=region_id))
        assert before == after == 1


def test_observation_contract_matches_persisted_line(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        result = _result()
        store.save_result(run_id, result, region_key=REGION_KEY, role="title_block")
        observations = store.get_observations(region_id=region_id)
        assert len(observations) == 1
        obs = observations[0]
        assert obs.observation_id == make_observation_id(
            source_file_sha256=SHA,
            page_uid=PAGE,
            region_id=region_id,
            line_index=0,
            raw_text="DWG NO A-101",
            model_sha256="f" * 64,
            render_id="render-1",
        )
        assert obs.role == "title_block"
        assert obs.region_key == REGION_KEY
        ref = obs.to_source_ref()
        assert ref.page_uid == PAGE
        assert ref.source_file_sha256 == SHA
        assert ref.anchor_key == obs.observation_id
        assert ref.text == "DWG NO A-101"
        assert (ref.x0, ref.y0, ref.x1, ref.y1) == (10.0, 20.0, 110.0, 40.0)
        assert obs.to_dict()["schema_version"]
        assert obs.from_dict(obs.to_dict()) == obs


def test_hypotheses_persist_with_region(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        store.save_result(run_id, _result("A-1O1"), region_key=REGION_KEY, role="title_block")
        line = store.get_lines(region_id)[0]
        hypothesis_id = store.add_hypothesis(
            region_id=region_id,
            kind="drawing_identifier",
            raw_text="A-1O1",
            alternatives=["A-101", "A-IOI"],
            normalized_value="A-1O1",
            confidence=0.72,
            status="ambiguous",
            reason="zero_oh/one_eye_ell",
            line_key=line["line_key"],
        )
        rows = store.get_hypotheses(region_id)
        assert rows[0]["hypothesis_id"] == hypothesis_id
        assert json.loads(rows[0]["alternatives_json"]) == ["A-101", "A-IOI"]
        assert rows[0]["line_id"] == line["line_id"]


def test_failed_region_is_unread_not_clean(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        _seed(db)
        store, run_id, region_id = _start(db)
        store.mark_region(region_id, status="failed", error="inference error")
        completeness = store.recompute_completeness(
            page_uid=PAGE,
            source_file_sha256=SHA,
            native_complete=False,
            ocr_required=True,
        )
        assert completeness.page_status == PAGE_UNREAD
        assert completeness.regions_unread == 1
        assert completeness.ocr_complete is False
        assert any("OCR failed" in reason for reason in completeness.reasons)
        assert completeness.engineering_analysis_status == ENGINEERING_NOT_EVALUATED


