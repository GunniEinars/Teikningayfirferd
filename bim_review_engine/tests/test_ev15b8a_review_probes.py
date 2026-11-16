"""EV-15B-8A: independent adversarial review probes on the EV-15B-7 tree (a62bce5).

This file is written by the EV-15B-8A review session. Every confirmed defect is a
strict xfail asserting the CORRECT behaviour, so a later fix turns the test into a
strict XPASS and forces the probe to be updated. Passing probes document claims
that were attacked and held.

Target: commit a62bce5 (EV-15B-7 + EV-15B-8 key boundary). The probes use synthetic
OCR observations and a temporary SQLite database; they never read production data,
drawings, the held-out family or the network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim_engine import local_vlm as local_vlm_module
from bim_engine import ocr_fusion, ocr_integration, services_status
from bim_engine.drawing_identity import build_identity, extract_titleblock
from bim_engine.index_store import IndexStore
from bim_engine.indexing import fallback_block_is_title_block
from bim_engine.local_vlm import LocalLlamaServer, LocalVlmAssets
from bim_engine.ocr_engine import OcrImage, OcrLine, OcrResult
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_fusion import fuse_native_and_ocr
from bim_engine.profiles import get_profile
from bim_engine.references import extract_markers_and_references
from bim_engine.storage import Database
from bim_engine.textgroups import SpanRef

PAGE = "review-page"
PAGE_W = 842.0
PAGE_H = 1191.0


def _obs(text, bbox, index=0, *, role="body", region_id="body", confidence=0.95, orientation=0):
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    return OcrObservation(
        observation_id=f"probe-{region_id}-{index}",
        source_file_sha256="a" * 64,
        page_uid=PAGE,
        page_index=0,
        region_id=region_id,
        region_key=region_id,
        role=role,
        raw_text=text,
        normalized_text=" ".join(text.split()),
        polygon=polygon,
        bbox=tuple(float(v) for v in bbox),
        pixel_polygon=polygon,
        confidence=float(confidence),
        engine="probe",
        engine_version="1.0",
        model_id="probe",
        model_sha256="0" * 64,
        manifest_id="probe",
        preprocessing="none",
        preprocessing_version="probe",
        render_id="probe-render",
        line_index=int(index),
        orientation=int(orientation),
    )


def _fuse(observations, *, profile=None):
    return fuse_native_and_ocr(
        [],
        list(observations),
        profile=profile or get_profile(None),
        page_width=PAGE_W,
        page_height=PAGE_H,
    )


def _identity(observations, *, rel_path="probe.pdf"):
    profile = get_profile(None)
    fusion = _fuse(observations, profile=profile)
    return (
        build_identity(PAGE, rel_path, fusion.runs, profile, PAGE_W, PAGE_H),
        fusion,
        profile,
    )


def _fallback_accepts(observations) -> bool:
    """Exactly the indexing.py fallback acceptance predicate, without a database."""

    identity, fusion, profile = _identity(observations)
    gate = fallback_block_is_title_block(
        identity.evidence, fusion.runs, profile, PAGE_W, PAGE_H
    )
    return bool(
        identity.identifier_authority == "ocr_supported"
        and identity.full_identifier
        and gate
    )


# ---------------------------------------------------------------------------
# Attack 1: false identity from the body-tile fallback
# ---------------------------------------------------------------------------

FALLBACK_CASES = {
    "notes_block_with_rev": [
        ("NOTES", (60, 100, 110, 112)),
        ("DRAWING NO.", (60, 130, 170, 142)),
        ("A-102", (60, 144, 110, 158)),
        ("REV", (60, 170, 90, 182)),
        ("C", (60, 184, 72, 198)),
    ],
    "single_row_register": [
        ("DRAWING NO.", (60, 100, 170, 112)),
        ("REV", (200, 100, 230, 112)),
        ("D-301", (60, 114, 110, 128)),
        ("A", (200, 114, 212, 128)),
    ],
    "detail_mini_title_block": [
        ("DETAIL A", (250, 420, 320, 432)),
        ("DRAWING NO.", (300, 500, 400, 512)),
        ("D-201", (300, 514, 350, 528)),
        ("REVISION", (300, 540, 370, 552)),
        ("B", (300, 554, 312, 568)),
        ("SCALE", (300, 580, 350, 592)),
        ("1:20", (300, 594, 340, 608)),
    ],
    "foreign_discipline_stamp": [
        ("VENDOR LTD", (40, 1000, 140, 1012)),
        ("DRAWING NO.", (40, 1020, 150, 1032)),
        ("V-9001", (40, 1034, 100, 1048)),
        ("REV", (40, 1060, 70, 1072)),
        ("C", (40, 1074, 52, 1088)),
        ("PROJECT NO.", (40, 1100, 140, 1112)),
        ("P-777", (40, 1114, 90, 1128)),
    ],
    "keynote_legend": [
        ("KEYNOTE LEGEND", (60, 200, 200, 212)),
        ("SHEET NO.", (60, 230, 160, 242)),
        ("REV", (200, 230, 230, 242)),
        ("K-1", (60, 244, 100, 258)),
        ("A", (200, 244, 212, 258)),
    ],
}


@pytest.mark.parametrize("case", sorted(FALLBACK_CASES))
@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8A F1: the body-tile fallback accepts a body block, notes block, "
        "register row, foreign stamp or legend as the sheet identity because its "
        "only gate is two distinct field labels near the drawing-number label"
    ),
)
def test_body_tile_fallback_never_adopts_a_block_that_is_not_the_sheet_title_block(case):
    boxes = FALLBACK_CASES[case]
    observations = [_obs(text, bbox, i) for i, (text, bbox) in enumerate(boxes)]
    assert not _fallback_accepts(observations)


def test_body_tile_fallback_still_refuses_a_single_labelled_number():
    observations = [
        _obs("NOTES", (60, 100, 110, 112), 0),
        _obs("DRAWING NO.", (60, 130, 170, 142), 1),
        _obs("A-102", (60, 144, 110, 158), 2),
    ]
    assert not _fallback_accepts(observations)


def test_two_labelled_blocks_with_different_numbers_stay_ambiguous():
    observations = [
        _obs("DRAWING NO.", (60, 700, 160, 712), 0),
        _obs("A-101", (60, 714, 110, 728), 1),
        _obs("REVISION", (60, 740, 130, 752), 2),
        _obs("C", (60, 754, 72, 768), 3),
        _obs("DRAWING NO.", (600, 300, 700, 312), 4),
        _obs("B-202", (600, 314, 650, 328), 5),
        _obs("REVISION", (600, 340, 670, 352), 6),
        _obs("A", (600, 354, 612, 368), 7),
    ]
    identity, _fusion, _profile = _identity(observations)
    assert identity.identifier_authority == "ambiguous"
    assert identity.full_identifier is None


# ---------------------------------------------------------------------------
# Attack 2: wrong-sign / wrong-axis vertical text
# ---------------------------------------------------------------------------

SIDEWAYS_BASE = [
    ("DRAWING NO.", (418.3, 763.6, 439.2, 863.3)),
    ("A-101", (441.0, 787.7, 472.7, 865.1)),
    ("REVISION", (477.0, 793.1, 496.8, 863.7)),
    ("C", (500.0, 836.3, 524.5, 864.4)),
    ("SCALE", (532.4, 812.9, 553.0, 865.5)),
    ("1:50", (556.3, 815.4, 580.0, 861.0)),
]


def _fields_for(boxes):
    profile = get_profile(None)
    observations = [_obs(text, bbox, i, role="title_block") for i, (text, bbox) in enumerate(boxes)]
    fusion = ocr_integration._fuse_identity_observations(
        [],
        observations,
        profile=profile,
        page_width=PAGE_W,
        page_height=PAGE_H,
        collection_hints=None,
        native_runs=(),
    )
    titleblock = extract_titleblock(list(fusion.runs), profile, PAGE_W, PAGE_H)
    return {o.key: o.value for o in titleblock.field_observations}


@pytest.mark.parametrize(
    "boxes",
    [
        SIDEWAYS_BASE,
        # value above its label in the stored frame: the sign trial must flip
        [
            ("A-101", (418.3, 763.6, 450.0, 841.0)),
            ("DRAWING NO.", (452.0, 763.6, 472.9, 863.3)),
            ("C", (485.0, 763.6, 509.5, 791.7)),
            ("REVISION", (511.0, 763.6, 530.8, 834.2)),
            ("1:50", (543.0, 763.6, 566.7, 809.2)),
            ("SCALE", (568.0, 763.6, 588.6, 816.2)),
        ],
        # two columns far apart
        [
            ("DRAWING NO.", (300, 763.6, 320.9, 863.3)),
            ("A-101", (330, 787.7, 361.7, 865.1)),
            ("REVISION", (620, 793.1, 639.8, 863.7)),
            ("C", (650, 836.3, 674.5, 864.4)),
            ("SCALE", (700, 812.9, 720.6, 865.5)),
            ("1:50", (730, 815.4, 753.7, 861.0)),
        ],
    ],
)
def test_sideways_title_block_resolves_all_three_fields(boxes):
    fields = _fields_for(boxes)
    assert fields.get("drawing_number") == "A-101"
    assert fields.get("issue") == "C"
    assert fields.get("scale") == "1:50"


def test_two_vertical_dimension_strings_do_not_turn_short_tokens_sideways():
    boxes = [
        ("DRAWING NO.", (520, 800, 620, 812)),
        ("A-101", (520, 814, 570, 828)),
        ("REVISION", (520, 840, 590, 852)),
        ("C", (520, 854, 532, 868)),
        ("SCALE", (520, 880, 570, 892)),
        ("1:50", (520, 894, 560, 908)),
        ("3200", (700, 600, 716, 700)),
        ("4500", (730, 600, 746, 720)),
    ]
    fields = _fields_for(boxes)
    assert fields.get("drawing_number") == "A-101"
    assert fields.get("issue") == "C"
    assert fields.get("scale") == "1:50"


@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8A F2: when vertical dimension strings are the majority of the "
        "long lines in a shared OCR region, the short revision token inherits the "
        "vertical direction and the issue field is lost on an upright title block"
    ),
)
def test_mixed_crop_with_a_vertical_majority_keeps_an_upright_revision():
    boxes = [
        ("DRAWING NO.", (520, 800, 620, 812)),
        ("A-101", (520, 814, 570, 828)),
        ("REVISION", (520, 840, 590, 852)),
        ("C", (520, 854, 532, 868)),
        ("SCALE", (520, 880, 570, 892)),
        ("1:50", (520, 894, 560, 908)),
    ]
    for i in range(6):
        boxes.append((str(3200 + i * 100), (700 + i * 30, 600, 716 + i * 30, 700 + i * 10)))
    assert _fields_for(boxes).get("issue") == "C"


# ---------------------------------------------------------------------------
# Attack 3: rotation selection cost
# ---------------------------------------------------------------------------


class _FakeEngine:
    def __init__(self, tall: bool):
        self.tall = tall
        self.calls: list[int] = []

    def recognize(self, request):
        rotation = int(request.pre_rotation_degrees)
        self.calls.append(rotation)
        if self.tall:
            boxes = [
                ("DRAWING NO.", (400, 700, 420, 800)),
                ("A-101", (430, 730, 460, 800)),
                ("REVISION", (470, 730, 490, 800)),
                ("C", (500, 780, 512, 795)),
            ]
        else:
            boxes = [
                ("DRAWING NO.", (400, 700, 500, 712)),
                ("A-101", (400, 714, 450, 728)),
                ("REVISION", (400, 740, 470, 752)),
                ("C", (400, 754, 412, 768)),
            ]
        lines = tuple(
            OcrLine(
                raw_text=text,
                normalized_text=text,
                polygon=(
                    (bbox[0], bbox[1]),
                    (bbox[2], bbox[1]),
                    (bbox[2], bbox[3]),
                    (bbox[0], bbox[3]),
                ),
                bbox=tuple(float(v) for v in bbox),
                pixel_polygon=(),
                confidence=0.95,
                line_index=index,
                orientation=rotation,
                region_id="probe-region",
            )
            for index, (text, bbox) in enumerate(boxes)
        )
        return OcrResult(
            region_id="probe-region",
            page_uid=PAGE,
            source_file_sha256="a" * 64,
            render_id="probe-render",
            lines=lines,
            engine="probe",
            engine_version="1",
            manifest_id="probe",
            model_sha256="0" * 64,
            preprocessing="none",
            preprocessing_version="probe",
            elapsed_ms=1.0,
            image_width=100,
            image_height=100,
            rotation=rotation,
        )


class _FakeStore:
    def cache_put(self, *_args, **_kwargs):
        return None

    def add_hypothesis(self, **_kwargs):
        return None


@dataclass
class _FakeRuntime:
    engine: _FakeEngine
    store: _FakeStore
    rotations_attempted: int = 0
    deskew_attempts: int = 0
    inferences: int = 0
    inference_timeout_this_region: bool = False
    inference_timeouts_total: int = 0
    last_identity_evidence: object = None


def _rotation_cost(tall: bool, gate: float) -> int:
    entry = ocr_integration._PlannedRegion(
        region_key="probe-region",
        role="title_block",
        bbox=(300.0, 600.0, 800.0, 1100.0),
        dpi=200.0,
        preprocessing="none",
        preprocessing_version="probe",
        rotation_candidates=(0, 90, 180, 270),
        reason="probe",
    )
    image = OcrImage(
        pixels=None,
        clip=(300.0, 600.0, 800.0, 1100.0),
        page_uid=PAGE,
        dpi=200.0,
        rotation=0,
    )
    context = ocr_integration._RegionCacheContext(
        keys={(rotation, 0.0): f"key-{rotation}" for rotation in (0, 90, 180, 270)},
        candidates=((0, 0.0), (90, 0.0), (180, 0.0), (270, 0.0)),
        engine_id="probe",
        engine_version="1",
        manifest_id="probe",
        model_sha256="0" * 64,
        params_hash="probe",
    )
    runtime = _FakeRuntime(engine=_FakeEngine(tall), store=_FakeStore())
    original_gate = ocr_integration.ORIENTATION_CONSISTENT_MIN
    ocr_integration.ORIENTATION_CONSISTENT_MIN = gate
    try:
        ocr_integration._run_region_ocr(
            runtime=runtime,
            entry=entry,
            image=image,
            region_id="probe-region",
            source_sha256="a" * 64,
            context=context,
            allow_deskew=False,
        )
    finally:
        ocr_integration.ORIENTATION_CONSISTENT_MIN = original_gate
    return runtime.rotations_attempted


def test_sideways_identity_rotation_cost_is_bounded_at_two_times():
    before = [_rotation_cost(True, 0.0) for _ in range(10)]
    after = [_rotation_cost(True, ocr_integration.ORIENTATION_CONSISTENT_MIN) for _ in range(10)]
    assert before == [2] * 10
    assert after == [4] * 10
    assert sum(after) / sum(before) == 2.0
    assert max(after) <= ocr_integration.MAX_ROTATION_ATTEMPTS


def test_upright_identity_rotation_cost_is_unchanged():
    before = [_rotation_cost(False, 0.0) for _ in range(10)]
    after = [_rotation_cost(False, ocr_integration.ORIENTATION_CONSISTENT_MIN) for _ in range(10)]
    assert before == after == [2] * 10


# ---------------------------------------------------------------------------
# Attack 4: cache and version identity
# ---------------------------------------------------------------------------


def _indexed_database(tmp_path: Path, rule_version: str) -> Database:
    db = Database(tmp_path / "review.db")
    db.init_schema()
    db.conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-1','now','root','created','0',19,1)"
    )
    db.conn.execute(
        "INSERT INTO source_files(sha256, size_bytes, first_seen_at, validation_status) "
        "VALUES(?, 1, 'now', 'valid')",
        ("c" * 64,),
    )
    db.conn.execute(
        "INSERT INTO pages(page_uid, sha256, page_index, extraction_status) "
        "VALUES('page-1', ?, 0, 'extracted')",
        ("c" * 64,),
    )
    db.conn.execute(
        "INSERT INTO run_files(run_id, rel_path, sha256, status, discovered_at) "
        "VALUES('run-1','probe.pdf', ?, 'indexed','now')",
        ("c" * 64,),
    )
    db.conn.execute(
        "INSERT INTO run_pages(run_id, run_file_id, page_uid, page_index, status) "
        "VALUES('run-1', 1, 'page-1', 0, 'completed')"
    )
    db.conn.execute(
        "INSERT INTO index_states(run_id, page_uid, status, rule_version) "
        "VALUES('run-1','page-1','indexed',?)",
        (rule_version,),
    )
    return db


def test_an_index_completed_at_the_previous_rule_version_is_requeued(tmp_path):
    db = _indexed_database(tmp_path, "2.9.22")
    try:
        store = IndexStore(db)
        pending = store.pending_pages("run-1", "2.9.23")
        assert [row["page_uid"] for row in pending] == ["page-1"]
        assert store.pending_pages("run-1", "2.9.22") == []
    finally:
        db.conn.close()


def test_ocr_cache_identity_changes_with_the_integration_version(monkeypatch):
    config = SimpleNamespace(
        ocr_num_threads=2,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=0,
        ocr_min_confidence=0.0,
    )
    monkeypatch.setattr(ocr_integration, "OCR_INTEGRATION_VERSION", "1.4.0")
    old = ocr_integration._params_hash(config, "none", (0, 90, 180, 270), 200.0)
    monkeypatch.setattr(ocr_integration, "OCR_INTEGRATION_VERSION", "1.5.0")
    new = ocr_integration._params_hash(config, "none", (0, 90, 180, 270), 200.0)
    assert old != new


# ---------------------------------------------------------------------------
# Attack 5: shared fusion side effects on references and markers
# ---------------------------------------------------------------------------


def _old_projection(observation, index, **_kwargs):
    """The pre-EV-15B-7 observation_to_span direction (applied rotation only)."""

    direction = ocr_fusion.reading_direction(int(observation.orientation) % 360)
    x0, y0, x1, y1 = (float(v) for v in observation.bbox)
    return SpanRef(
        block_no=ocr_fusion.OCR_BLOCK_BASE + int(index),
        line_no=0,
        span_no=0,
        text=observation.raw_text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        font="ocr",
        size=ocr_fusion._estimated_text_size(observation.bbox, direction),
        direction_x=direction[0],
        direction_y=direction[1],
        evidence_origin="ocr",
        confidence=float(observation.confidence),
        observation_id=observation.observation_id,
    )


def _references_for(observations):
    identity, fusion, profile = _identity(observations)
    references, markers = extract_markers_and_references(
        fusion.runs, profile, identity, PAGE_W, PAGE_H
    )
    return fusion, references, markers


def _split_sideways_reference_observations():
    return [
        _obs("DRAWING NO.", (500, 1000, 600, 1012), 0, role="title_block", region_id="tb"),
        _obs("A-101", (500, 1014, 550, 1028), 1, role="title_block", region_id="tb"),
        _obs("SEE DWG", (700, 300, 720, 380), 2),
        _obs("C50.101", (700, 382, 720, 440), 3),
    ]


def test_native_only_fusion_is_unchanged_by_the_ocr_projection_rule():
    native = [
        SpanRef(
            block_no=1,
            line_no=0,
            span_no=0,
            text="A-101",
            x0=100.0,
            y0=100.0,
            x1=160.0,
            y1=112.0,
            evidence_origin="native",
        )
    ]
    result = fuse_native_and_ocr(
        native, [], profile=get_profile(None), page_width=PAGE_W, page_height=PAGE_H
    )
    assert [(run.text, run.direction_x, run.direction_y) for run in result.runs] == [
        ("A-101", 1.0, 0.0)
    ]


@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8A F3: the shared stored-axis rule changes the fusion of a scanned "
        "body line and a cue/target reference split across two OCR lines is lost "
        "(the two boxes merge into one run with no separator)"
    ),
)
def test_a_sideways_reference_split_across_two_ocr_lines_is_still_extracted():
    _fusion, references, _markers = _references_for(_split_sideways_reference_observations())
    assert any(ref.normalized_identifier == "C50.101" for ref in references)


def test_a_sideways_reference_on_one_ocr_line_is_still_extracted():
    observations = [
        _obs("DRAWING NO.", (500, 1000, 600, 1012), 0, role="title_block", region_id="tb"),
        _obs("A-101", (500, 1014, 550, 1028), 1, role="title_block", region_id="tb"),
        _obs("SEE DWG C50.101", (700, 300, 720, 460), 2),
    ]
    _fusion, references, _markers = _references_for(observations)
    assert any(ref.normalized_identifier == "C50.101" for ref in references)


# ---------------------------------------------------------------------------
# Attack 6: the key boundary
# ---------------------------------------------------------------------------


class _FakeProcess:
    def poll(self):
        return None

    def terminate(self):
        return None

    def wait(self, timeout=None):
        return 0

    def kill(self):
        return None


@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8A F4: the local llama-server child receives the whole process "
        "environment, including DEEPSEEK_API_KEY"
    ),
)
def test_local_vlm_child_does_not_receive_the_api_key(tmp_path, monkeypatch):
    for name in ("model.gguf", "mmproj.gguf", "llama-server.exe"):
        (tmp_path / name).write_bytes(b"probe")
    assets = LocalVlmAssets(
        model_id="probe",
        revision="r1",
        quantization="q4",
        model_path=tmp_path / "model.gguf",
        model_sha256="a" * 64,
        model_bytes=5,
        mmproj_path=tmp_path / "mmproj.gguf",
        mmproj_sha256="b" * 64,
        mmproj_bytes=5,
        runtime_build="probe",
        llama_server_path=tmp_path / "llama-server.exe",
        llama_server_sha256="c" * 64,
    )
    captured: dict = {}

    def fake_popen(_command, **kwargs):
        captured.update(kwargs)
        return _FakeProcess()

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-probe-never-send")
    monkeypatch.setattr(local_vlm_module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(
        local_vlm_module.urllib.request, "urlopen", lambda *_a, **_k: (_ for _ in ()).throw(OSError("no server"))
    )
    monkeypatch.setattr(local_vlm_module.time, "sleep", lambda _seconds: None)
    # The reviewed code deadlocks in stop() while start() holds its lock; that is
    # outside this probe's claim and is reported separately in the review report.
    monkeypatch.setattr(LocalLlamaServer, "stop", lambda self: None)
    server = LocalLlamaServer(assets=assets, load_timeout_s=0.05)
    with pytest.raises(local_vlm_module.LocalVlmUnavailable):
        server.start()
    assert "DEEPSEEK_API_KEY" not in (captured.get("env") or {})


# ---------------------------------------------------------------------------
# Attack 7: services status honesty
# ---------------------------------------------------------------------------


def test_services_status_reports_a_missing_ocr_model_as_unavailable():
    def missing_ocr(_config):
        return {
            "available": False,
            "state": "unavailable",
            "reason": "model files are missing",
            "doctor": {},
        }

    status = services_status.build_services_status(
        SimpleNamespace(),
        ocr_status_fn=missing_ocr,
        local_vlm_status_fn=lambda _config: {"available": False, "state": "disabled", "reason": "off"},
    )
    ocr = next(entry for entry in status["services"] if entry["key"] == "ocr")
    assert ocr["available"] is False
    assert ocr["state"] == "unavailable"


@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8A F5: raster_stack and raster_dimension_apparatus report "
        "'available' when OpenCV (cv2) cannot be imported, although "
        "raster_dimensions._lazy_cv() then returns no apparatus at all"
    ),
)
def test_services_status_requires_opencv_for_the_raster_apparatus(monkeypatch):
    real_probe = services_status._probe_import

    def probe(module, version_attr="__version__"):
        if module == "cv2":
            return False, None, "ImportError: cv2 missing"
        if module == "numpy":
            return True, "1.26.0", None
        return real_probe(module, version_attr)

    monkeypatch.setattr(services_status, "_probe_import", probe)
    status = services_status.build_services_status(
        SimpleNamespace(),
        ocr_status_fn=lambda _config: {"available": True, "state": "available", "doctor": {}},
        local_vlm_status_fn=lambda _config: {"available": False, "state": "disabled", "reason": "off"},
    )
    by_key = {entry["key"]: entry for entry in status["services"]}
    assert by_key["raster_stack"]["available"] is False
    assert by_key["raster_dimension_apparatus"]["available"] is False


def test_services_status_optional_vlm_off_is_not_reported_as_a_core_failure():
    status = services_status.build_services_status(
        SimpleNamespace(),
        ocr_status_fn=lambda _config: {"available": True, "state": "available", "doctor": {}},
        local_vlm_status_fn=lambda _config: {"available": False, "state": "disabled", "reason": "off"},
    )
    vlm = next(entry for entry in status["services"] if entry["key"] == "local_vlm")
    assert vlm["role"] == "optional"
    assert vlm["available"] is False
    # An optional service being off is not a core availability failure.
    assert status["all_core_available"] is True
