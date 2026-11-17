"""EV-15B-8E: independent adversarial review probes for the OCR identity gate,
the left-edge priors, the result-score order and the EV-15B-8I F2/F3 changes.

Read-only review. Every confirmed defect is a strict xfail asserting the CORRECT
behaviour, so a later fix turns it into a strict XPASS and forces this file to be
updated. Passing probes document claims that were attacked and held.

The probes use synthetic observations, code-generated fixture spans and a
temporary SQLite database. They never read production data, a real drawing, the
held-out family, the network or a model provider.
"""

from __future__ import annotations

import json

import pytest

from bim_engine import (
    drawing_evidence,
    grid_subject_comparison,
    identity_guard,
    ocr_documentary_evidence,
    opening_property_consistency,
    opening_schedule,
    report_pdf,
)
from bim_engine.config import Config
from bim_engine.drawing_identity import build_identity
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController, fallback_block_is_title_block
from bim_engine.local_vlm import _server_environment
from bim_engine.ocr_engine import OcrLine, OcrResult
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_fusion import _vertical_context_direction, fuse_native_and_ocr
from bim_engine.ocr_integration import (
    _deferred_left_priors,
    _label_geometry_score,
    _label_order_score,
    _result_score,
    _titleblock_labels_seen,
)
from bim_engine.ocr_policy import OcrMode, OcrPlan
from bim_engine.profiles import get_profile, norm_identifier, titleblock_label_lookup
from bim_engine.storage import Database
from bim_engine.textgroups import SpanRef, _make_run
from tests._seed import seed_run, title_block_spans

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


def _identity(boxes):
    profile = get_profile(None)
    observations = [_obs(text, bbox, i) for i, (text, bbox) in enumerate(boxes)]
    fusion = fuse_native_and_ocr(
        [], observations, profile=profile, page_width=PAGE_W, page_height=PAGE_H
    )
    identity = build_identity(PAGE, "probe.pdf", fusion.runs, profile, PAGE_W, PAGE_H)
    return identity, fusion, profile


def _fallback_accepts(boxes) -> bool:
    identity, fusion, profile = _identity(boxes)
    gate = fallback_block_is_title_block(
        identity.evidence, fusion.runs, profile, PAGE_W, PAGE_H
    )
    return bool(
        identity.identifier_authority == "ocr_supported"
        and identity.full_identifier
        and gate
    )


def _line(text, bbox, index, orientation=0):
    polygon = (
        (bbox[0], bbox[1]),
        (bbox[2], bbox[1]),
        (bbox[2], bbox[3]),
        (bbox[0], bbox[3]),
    )
    return OcrLine(
        raw_text=text,
        normalized_text=text,
        polygon=polygon,
        bbox=bbox,
        pixel_polygon=polygon,
        confidence=0.95,
        line_index=index,
        orientation=orientation,
        region_id="probe",
    )


def _result(lines, rotation):
    return OcrResult(
        region_id="probe",
        page_uid=PAGE,
        source_file_sha256="a" * 64,
        render_id="probe",
        lines=tuple(lines),
        engine="probe",
        engine_version="1.0",
        manifest_id="probe",
        model_sha256="0" * 64,
        preprocessing="none",
        preprocessing_version="probe",
        elapsed_ms=1.0,
        image_width=100,
        image_height=100,
        rotation=rotation,
    )


def _span(text, x0, y0, x1, y1, observation_id):
    return SpanRef(
        block_no=1,
        line_no=1,
        span_no=1,
        text=text,
        x0=float(x0),
        y0=float(y0),
        x1=float(x1),
        y1=float(y1),
        font="Arial",
        size=10.0,
        direction_x=1.0,
        direction_y=0.0,
        evidence_origin="ocr",
        confidence=0.95,
        observation_id=observation_id,
    )


# ---------------------------------------------------------------------------
# A temporary indexed run whose OCR identity is the page's own project number
# ---------------------------------------------------------------------------


def _indexed(tmp_path, run_id="run-8e", number="A-101"):
    cfg = Config(data_dir=tmp_path / "data")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    seed_run(
        db,
        [{"rel_path": "s0.pdf", "spans": title_block_spans(number)}],
        run_id=run_id,
        source_root="C:/ev15b8e",
    )
    IndexingController(db, cfg).index_run(run_id)
    uid = db.conn.execute(
        "SELECT page_uid FROM drawing_identities WHERE run_id = ?", (run_id,)
    ).fetchone()["page_uid"]
    return db, run_id, str(uid)


def _make_ocr_gate_failed(db, run_id, uid, number):
    row = db.conn.execute(
        "SELECT identity_id, evidence_json FROM drawing_identities "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    evidence = json.loads(row["evidence_json"] or "{}")
    evidence["titleblock_evidence_origin"] = "ocr"
    evidence["ocr_only_titleblock_identity"] = True
    evidence["identifier_authority"] = "ocr_supported"
    evidence["ocr_identity_gate"] = {"version": 1, "passed": False}
    with db.conn:
        db.conn.execute(
            "UPDATE drawing_identities SET full_identifier = ?, "
            "normalized_identifier = ?, titleblock_identifier = ?, "
            "identifier_source = 'titleblock', evidence_json = ? WHERE identity_id = ?",
            (
                number,
                norm_identifier(number),
                number,
                json.dumps(evidence, ensure_ascii=False, sort_keys=True),
                row["identity_id"],
            ),
        )
    identity_guard.annotate(db.conn, run_id)


# ---------------------------------------------------------------------------
# Attack 1a: a REAL title block that the gate rejects
# ---------------------------------------------------------------------------

REAL_MINIMAL_BLOCKS = {
    "icelandic_number_title_revision": [
        ("TEIKNINGANÚMER", (600, 900, 740, 912)),
        ("A-101", (600, 914, 650, 928)),
        ("HEITI", (600, 940, 640, 952)),
        ("GRUNNMYND", (600, 954, 700, 968)),
        ("ÚTGÁFA", (600, 980, 650, 992)),
        ("C", (600, 994, 612, 1008)),
    ],
    "english_number_title_revision": [
        ("DRAWING NO.", (600, 900, 740, 912)),
        ("A-101", (600, 914, 650, 928)),
        ("TITLE", (600, 940, 640, 952)),
        ("FLOOR PLAN", (600, 954, 700, 968)),
        ("REVISION", (600, 980, 650, 992)),
        ("C", (600, 994, 612, 1008)),
    ],
    "icelandic_number_scale_revision": [
        ("TEIKNINGANÚMER", (600, 900, 740, 912)),
        ("A-101", (600, 914, 650, 928)),
        ("MÆLIKVARÐI", (600, 940, 700, 952)),
        ("1:50", (600, 954, 640, 968)),
        ("ÚTGÁFA", (600, 980, 650, 992)),
        ("C", (600, 994, 612, 1008)),
    ],
}


@pytest.mark.parametrize("case", sorted(REAL_MINIMAL_BLOCKS))
@pytest.mark.xfail(
    strict=True,
    reason="EV-15B-8E F1: a real minimal OCR title block is gated as if it were not a block",
)
def test_gate_keeps_a_real_minimal_title_block(case):
    identity, fusion, profile = _identity(REAL_MINIMAL_BLOCKS[case])
    assert identity.identifier_authority == "ocr_supported"
    assert identity.full_identifier == "A-101"
    assert fallback_block_is_title_block(
        identity.evidence, fusion.runs, profile, PAGE_W, PAGE_H
    ) is True


def test_gate_false_is_the_effective_view(tmp_path):
    """The production consequence of F1: the stored number stays, the view is blank."""

    db, run_id, uid = _indexed(tmp_path)
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    assert identity_guard.compute_rejections(db.conn, run_id) == {
        uid: identity_guard.REASON_OCR_BLOCK_GATE
    }
    row = db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    assert row["full_identifier"] == "A-101"
    assert identity_guard.effective_identity(row)["full_identifier"] is None


# ---------------------------------------------------------------------------
# Attack 1b: a block that is NOT the sheet title block but passes the gate
# ---------------------------------------------------------------------------

NOT_TITLE_BLOCKS = {
    "revision_table_date_drawn_drawing_no": [
        ("DATE", (240, 230, 280, 242)),
        ("DRAWN BY", (300, 230, 380, 242)),
        ("DRAWING NO.", (400, 230, 510, 242)),
        ("16.03.2024", (240, 246, 320, 260)),
        ("AB", (300, 246, 320, 260)),
        ("A-101", (400, 246, 450, 260)),
    ],
    "legend_scale_date_sheet_no": [
        ("KEY PLAN LEGEND", (60, 600, 220, 612)),
        ("SCALE", (60, 630, 110, 642)),
        ("DATE", (160, 630, 200, 642)),
        ("SHEET NO.", (250, 630, 330, 642)),
        ("1:100", (60, 646, 110, 660)),
        ("16.03.2024", (160, 646, 240, 660)),
        ("L-01", (250, 646, 290, 660)),
    ],
    "three_label_approval_stamp": [
        ("APPROVED", (60, 1000, 130, 1012)),
        ("DRAWING NO.", (60, 1030, 170, 1042)),
        ("X-9001", (60, 1046, 110, 1060)),
        ("DATE", (60, 1070, 100, 1082)),
        ("16.03.2024", (60, 1086, 140, 1100)),
        ("CHECKED BY", (60, 1110, 140, 1122)),
        ("ZZ", (60, 1126, 80, 1140)),
    ],
}


@pytest.mark.parametrize("case", sorted(NOT_TITLE_BLOCKS))
@pytest.mark.xfail(
    strict=True,
    reason="EV-15B-8E F2: a non-title block with three field labels passes the OCR identity gate",
)
def test_gate_refuses_a_block_that_is_not_the_sheet_title_block(case):
    identity, _fusion, _profile = _identity(NOT_TITLE_BLOCKS[case])
    assert identity.identifier_authority == "ocr_supported"
    assert identity.full_identifier
    assert not _fallback_accepts(NOT_TITLE_BLOCKS[case])


# ---------------------------------------------------------------------------
# Attack 2: gate coverage — raw identity readers outside identity_guard
# ---------------------------------------------------------------------------


def _raw_reader_values(db, run_id, uid, number):
    """Every raw reader the review found, keyed by module path."""

    values = {}
    values["drawing_evidence._identity_map"] = (
        drawing_evidence._identity_map(db, run_id).get(uid, {}).get("full_identifier")
    )
    values["report_pdf._drawing_set"] = (
        report_pdf._drawing_set(db, run_id)["files"][0]["identifiers"]
    )
    values["opening_schedule._page_rows"] = (
        (opening_schedule._page_rows(db, run_id)[0].get("identity") or {}).get(
            "full_identifier"
        )
    )
    values["opening_property_consistency._identity_by_page"] = (
        opening_property_consistency._identity_by_page(db, run_id)
        .get(uid, {})
        .get("full_identifier")
    )
    values["grid_subject_comparison._source_identifier_for"] = (
        grid_subject_comparison._source_identifier_for(db, run_id, uid)
    )
    values["ocr_documentary_evidence._identity_index"] = (
        norm_identifier(number)
        in ocr_documentary_evidence._identity_index(db, run_id)
    )
    return values


# EV-15B-8J routed every reader below through the identity guard's effective
# view, so this probe is a plain passing test now (a regression re-fails it).
@pytest.mark.parametrize(
    "reader",
    [
        "drawing_evidence._identity_map",
        "report_pdf._drawing_set",
        "opening_schedule._page_rows",
        "opening_property_consistency._identity_by_page",
        "grid_subject_comparison._source_identifier_for",
        "ocr_documentary_evidence._identity_index",
    ],
)
def test_a_gated_number_does_not_reach_a_raw_identity_reader(tmp_path, reader):
    db, run_id, uid = _indexed(tmp_path, run_id=f"run-8e-{reader.split('.')[0]}")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    value = _raw_reader_values(db, run_id, uid, "A-101")[reader]
    if isinstance(value, list):
        assert "A-101" not in value
    elif isinstance(value, bool):
        assert value is False
    else:
        assert value in (None, "")


def test_effective_view_and_raw_column_differ_in_the_expected_direction(tmp_path):
    """Held control: the gate is in the effective view and the stored column is intact."""

    db, run_id, uid = _indexed(tmp_path, run_id="run-8e-control")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    row = db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    assert row["full_identifier"] == "A-101"
    assert identity_guard.effective_identity(row)["full_identifier"] is None


# ---------------------------------------------------------------------------
# Attack 3: guard rules, digest/skip and native immunity
# ---------------------------------------------------------------------------


def _native_db(tmp_path, run_id, number="A-101"):
    cfg = Config(data_dir=tmp_path / "data")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    seed_run(
        db,
        [{"rel_path": "s0.pdf", "spans": title_block_spans(number)}],
        run_id=run_id,
        source_root="C:/ev15b8e",
    )
    IndexingController(db, cfg).index_run(run_id)
    uid = db.conn.execute(
        "SELECT page_uid FROM drawing_identities WHERE run_id = ?", (run_id,)
    ).fetchone()["page_uid"]
    return db, run_id, str(uid)


def test_a_native_number_is_never_rejected_by_an_ocr_rule(tmp_path):
    db, run_id, uid = _native_db(tmp_path, "run-8e-native")
    row = db.conn.execute(
        "SELECT identity_id, evidence_json FROM drawing_identities "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    evidence = json.loads(row["evidence_json"] or "{}")
    evidence["ocr_identity_gate"] = {"version": 1, "passed": False}
    with db.conn:
        db.conn.execute(
            "UPDATE drawing_identities SET evidence_json = ? WHERE identity_id = ?",
            (json.dumps(evidence, ensure_ascii=False, sort_keys=True), row["identity_id"]),
        )
        db.conn.execute(
            "INSERT INTO titleblock_fields (run_id, page_uid, field_key, field_value, "
            "method, field_key_hash) VALUES (?, ?, 'project_number', 'A-101', "
            "'titleblock_label_slot', 'pn')",
            (run_id, uid),
        )
    reasons = set(identity_guard.compute_rejections(db.conn, run_id).values())
    assert identity_guard.REASON_OCR_BLOCK_GATE not in reasons
    assert identity_guard.REASON_OCR_PROJECT_FIELD not in reasons


def test_guard_digest_changes_with_every_identity_input(tmp_path):
    db, run_id, uid = _native_db(tmp_path, "run-8e-digest")
    before = identity_guard.input_digest(db.conn, run_id)
    with db.conn:
        db.conn.execute(
            "UPDATE drawing_identities SET full_identifier = 'A-102' "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, uid),
        )
    assert identity_guard.input_digest(db.conn, run_id) != before


def test_a_stale_guard_version_recomputes_the_annotation(tmp_path, monkeypatch):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8e-stale")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    store = IndexStore(db)
    monkeypatch.setattr(identity_guard, "IDENTITY_GUARD_VERSION", "1.1.0")
    store.annotate_identity_guard(run_id)
    monkeypatch.setattr(identity_guard, "IDENTITY_GUARD_VERSION", "1.2.0")
    store.annotate_identity_guard(run_id)
    row = db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, uid),
    ).fetchone()
    assert identity_guard.guard_reason(row) == identity_guard.REASON_OCR_BLOCK_GATE
    assert identity_guard.effective_identity(row)["full_identifier"] is None


def test_repeated_annotation_is_stable(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8e-repeat")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    first = identity_guard.compute_rejections(db.conn, run_id)
    identity_guard.annotate(db.conn, run_id)
    identity_guard.annotate(db.conn, run_id)
    assert identity_guard.compute_rejections(db.conn, run_id) == first == {
        uid: identity_guard.REASON_OCR_BLOCK_GATE
    }


# ---------------------------------------------------------------------------
# Attack 4: left-edge priors — cost, threshold, no empty region row
# ---------------------------------------------------------------------------


def _tiled_plan():
    return OcrPlan(
        page_uid=PAGE,
        mode=OcrMode.TILED,
        required=True,
        full_page_bbox=(0.0, 0.0, PAGE_W, PAGE_H),
    )


def test_left_priors_run_only_below_three_distinct_labels(tmp_path):
    cfg = Config(data_dir=tmp_path / "data", ocr_region_dpi=200)
    plan = _tiled_plan()
    deferred = _deferred_left_priors(plan, cfg)
    assert [entry.region_key for entry in deferred] == [
        "titleblock-prior-left",
        "titleblock-prior-left-top",
    ]
    assert len({entry.bbox for entry in deferred}) == 2
    lookup = titleblock_label_lookup(get_profile(None))

    two = [
        _obs("DRAWING NO.", (10, 10, 100, 20), 0, role="title_block"),
        _obs("SCALE", (10, 30, 60, 40), 1, role="title_block"),
    ]
    three = two + [_obs("DATE", (10, 50, 50, 60), 2, role="title_block")]
    assert _titleblock_labels_seen(two, lookup) == 2
    assert _titleblock_labels_seen(three, lookup) == 3
    assert _titleblock_labels_seen(two, lookup) < 3
    assert not _titleblock_labels_seen(three, lookup) < 3


def test_left_priors_add_two_planned_regions_only_on_blockless_pages(tmp_path):
    """Planned cost on ten synthetic pages: five normal blocks, five no block."""

    cfg = Config(data_dir=tmp_path / "data", ocr_region_dpi=200)
    lookup = titleblock_label_lookup(get_profile(None))
    added = 0
    for index in range(10):
        labels = (
            [
                _obs("DRAWING NO.", (10, 10, 100, 20), 0, role="title_block"),
                _obs("SCALE", (10, 30, 60, 40), 1, role="title_block"),
                _obs("DATE", (10, 50, 50, 60), 2, role="title_block"),
            ]
            if index < 5
            else []
        )
        if _titleblock_labels_seen(labels, lookup) < 3:
            added += len(_deferred_left_priors(_tiled_plan(), cfg))
    # Five blockless pages x two regions = ten planned extra regions; normal
    # pages pay nothing. Each region allows four rotations and no deskew.
    assert added == 10


# ---------------------------------------------------------------------------
# Attack 5: result-score order (geometry above the raw order test)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rotation", "label_box", "value_box"),
    [
        (0, (10, 100, 120, 110), (10, 50, 60, 60)),
        (90, (100, 10, 110, 120), (50, 10, 60, 60)),
    ],
)
@pytest.mark.xfail(
    strict=True,
    reason="EV-15B-8E F4: geometry-first order can select a garbled turn over a correct turn",
)
def test_geometry_first_score_does_not_prefer_a_garbled_read(rotation, label_box, value_box):
    lookup = titleblock_label_lookup(get_profile(None))
    opposite = (rotation + 180) % 360
    # Correct text, but the value sits before the label in the reading frame
    # (geometry 0). The raw OCR order is the upright order (order 1).
    correct = _result(
        [
            _line("DRAWING NO.", label_box, 0),
            _line("A-101", value_box, 1),
        ],
        rotation,
    )
    # Garbled text, the value sits after the label in the opposite frame
    # (geometry 1), and the raw OCR order is reversed (order 0).
    garbled = _result(
        [
            _line("A-1O1", value_box, 0),
            _line("DRAWING NO.", label_box, 1),
        ],
        opposite,
    )
    assert _label_order_score(correct, lookup) > _label_order_score(garbled, lookup)
    assert _label_geometry_score(garbled, lookup, opposite) > _label_geometry_score(
        correct, lookup, rotation
    )
    assert _result_score(garbled, opposite, 0.0, lookup) < _result_score(
        correct, rotation, 0.0, lookup
    )


# ---------------------------------------------------------------------------
# Attack 6: F2/F3 changes
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    reason="EV-15B-8E F5: a sideways short token loses its direction when a horizontal note is nearer",
)
def test_nearest_line_rule_keeps_a_sideways_short_token():
    observations = [
        _obs("ABCDE", (100, 100, 108, 220), 0, role="title_block"),
        _obs("FGHIJ", (300, 100, 308, 220), 1, role="title_block"),
        _obs("NOTE", (190, 140, 260, 150), 2, role="title_block"),
        _obs("C", (200, 143, 206, 152), 3, role="title_block"),
    ]
    directions = _vertical_context_direction(observations, None)
    assert directions.get("probe-body-3") == (0.0, 1.0)


def test_a_minority_of_vertical_lines_does_not_turn_an_upright_token_sideways():
    observations = [
        _obs("VERT1", (100, 100, 108, 220), 0, role="title_block"),
        _obs("VERT2", (120, 100, 128, 220), 1, role="title_block"),
    ]
    for index in range(10):
        observations.append(
            _obs(
                f"HORIZ{index}",
                (200, 300 + index * 15, 320, 310 + index * 15),
                2 + index,
                role="title_block",
            )
        )
    observations.append(_obs("C", (104, 150, 110, 159), 20, role="title_block"))
    directions = _vertical_context_direction(observations, None)
    assert directions.get("probe-body-20") is None


def test_an_abutting_identifier_gains_a_separator_but_stays_one_token():
    """F3: the separator is visible in the stored text; matching still folds it."""

    members = [
        _span("A-", 0, 100, 20, 110, "ocr-a"),
        _span("101", 20, 100, 50, 110, "ocr-b"),
    ]
    run = _make_run(1, members)
    assert run.text == "A- 101"
    assert norm_identifier(run.text) == norm_identifier("A-101") == "A-101"

    label = _span("TEIKNINGANÚMER", 0, 80, 140, 92, "ocr-label")
    value = _span(run.text, 0, 100, 50, 110, "ocr-value")
    identity = build_identity(
        PAGE,
        "probe.pdf",
        [_make_run(2, [label]), _make_run(3, [value])],
        get_profile(None),
        PAGE_W,
        PAGE_H,
    )
    assert identity.identifier_authority == "ocr_supported"
    assert norm_identifier(identity.full_identifier) == "A-101"


def test_native_span_runs_are_byte_identical():
    members = [
        SpanRef(1, 1, 0, "DRAWING NO.", 0, 0, 100, 10),
        SpanRef(1, 1, 1, " A-101", 100, 0, 150, 10),
    ]
    assert _make_run(1, members).text == "DRAWING NO. A-101"


# ---------------------------------------------------------------------------
# Attack 7: the local runtime environment allowlist
# ---------------------------------------------------------------------------


def test_runtime_environment_drops_secrets_and_keeps_the_os_allowlist(monkeypatch):
    for name, value in {
        "SYSTEMROOT": "C:\\Windows",
        "PATH": "C:\\Windows\\System32",
        "TEMP": "C:\\Temp",
        "USERPROFILE": "C:\\Users\\probe",
        "APPDATA": "C:\\Users\\probe\\AppData",
        "HOME": "C:\\Users\\probe",
        "OPENAI_API_KEY": "secret",
        "MY_PROVIDER_AUTH": "secret",
    }.items():
        monkeypatch.setenv(name, value)
    env = _server_environment({"CUDA_VISIBLE_DEVICES": "0", "HF_TOKEN": "secret"})
    assert env["SYSTEMROOT"] == "C:\\Windows"
    assert env["PATH"] == "C:\\Windows\\System32"
    assert env["TEMP"] == "C:\\Temp"
    assert env["CUDA_VISIBLE_DEVICES"] == "0"
    assert "OPENAI_API_KEY" not in env
    assert "MY_PROVIDER_AUTH" not in env
    assert "HF_TOKEN" not in env
    assert "USERPROFILE" not in env
    assert "APPDATA" not in env
    assert "HOME" not in env
