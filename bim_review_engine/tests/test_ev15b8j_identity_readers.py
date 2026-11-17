"""EV-15B-8J: every identity reader uses the guard's effective view.

The tripwire scan fails when a module reads a sheet-number column
(`full_identifier`, `normalized_identifier`, `titleblock_identifier`) straight
from `drawing_identities` without either routing it through
:mod:`bim_engine.identity_guard`'s effective-view helpers or being listed in the
explicit raw-reader allowlist below with a reason. A new raw reader therefore
fails this file until it is classified.

The reader tests use synthetic, code-generated title-block spans in a temporary
SQLite database. They never read production data, a real drawing, the held-out
family, the network or a model provider.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bim_engine import (
    analysis_coverage,
    cross_drawing,
    drawing_evidence,
    drawing_model,
    grid_subject_comparison,
    identity_guard,
    native_evidence,
    ocr_documentary_evidence,
    opening_property_consistency,
    opening_schedule,
    report_pdf,
    reporting,
    review_contract,
    semantic_corroboration,
    visual_controller,
    visual_planning,
)
from bim_engine.index_store import IndexStore
from tests.test_ev15b8e_review_probes import _indexed, _make_ocr_gate_failed

ENGINE = Path(__file__).resolve().parents[1] / "bim_engine"
COLUMNS = ("full_identifier", "normalized_identifier", "titleblock_identifier")

HELPER_NAMES = (
    "effective_identity",
    "effective_identities",
    "effective_identity_rows",
    "effective_identifier_by_page",
    "iter_effective_identities",
)

#: Readers converted by this phase: the module must now read identities through
#: one of the shared helpers.
CONVERTED_READERS = {
    "analysis_coverage": "coverage provenance counts and the guard-aware limitation",
    "cross_drawing": "cross-drawing graph node identifiers",
    "drawing_evidence": "finding/evidence drawing_identifier",
    "drawing_model": "page model identity (planner, skills, evidence)",
    "grid_subject_comparison": "grid comparison source identifier",
    "native_evidence": "native dimension source_identifier",
    "ocr_documentary_evidence": "corroboration identity index",
    "opening_property_consistency": "opening-property series/identifier",
    "opening_schedule": "opening-schedule page identity",
    "report_pdf": "PDF drawing-set identifiers",
    "reporting": "index-coverage identity rows and disagreement list",
    "review_contract": "comparison sides and input accountability",
    "semantic_corroboration": "identity verification and reference resolution",
    "visual_controller": "known identifiers and discovery/skill contexts",
    "visual_planning": "planned visual task identifiers",
}

#: Readers that already read an effective view built elsewhere (EV-9F and later).
SAFE_CONTEXT_READERS = {
    "bulk_review": "per-row effective_identity (EV-9F finish pass)",
    "duplicate_submission": "titleblock_identifier only behind guard_reason",
    "grid_correspondence": "identity rows mapped through effective_identity",
    "native_dimension_comparison": "identity rows mapped through effective_identity",
    "rules": "reads the rule context built from IndexStore.iter_effective_identities",
}

#: Explicitly allowed raw readers. Each must be a producer, an evaluation/dev tool
#: or a documented non-sheet-number key.
RAW_READER_ALLOWLIST = {
    "adaptive_analysis": "plan profile only; not a sheet-number claim (phase allowlist)",
    "benchmark_fixtures": "dev/evaluation fixture builder",
    "identity_guard": "the guard itself: it must see the stored number to judge it",
    "index_store": "identity writer, raw reader API and the effective-view helper caller",
    "phase5j1_evaluation": "dev/evaluation tool",
    "project_property_consistency": (
        "the printed identifier is the project/series grouping key (EV-9F documented "
        "design limit, not a sheet-number claim)"
    ),
    "qualification": "dev qualification tool",
    "storage": "schema definition only",
}

SQL_WINDOW = 400

_COLUMN_ACCESS = tuple(
    pattern
    for column in COLUMNS
    for pattern in (
        f'["{column}"]',
        f"['{column}']",
        f'.get("{column}")',
        f".get('{column}')",
    )
)
_STAR_QUERY = re.compile(r"(?is)select\s+\*\s+from\s+drawing_identities")
_RAW_API = ("get_identity_for_page", "iter_identities")


def _reads_identity_columns(text: str) -> bool:
    """True when the module reads an identity column the guard can blank."""

    for match in re.finditer(r"(?is)drawing_identities", text):
        window = text[
            max(0, match.start() - SQL_WINDOW) : match.end() + SQL_WINDOW
        ]
        if any(column in window for column in COLUMNS):
            return True
    access = any(pattern in text for pattern in _COLUMN_ACCESS)
    if not access:
        return False
    if _STAR_QUERY.search(text):
        return True
    return any(api in text for api in _RAW_API)


def _engine_sources() -> dict[str, str]:
    return {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted(ENGINE.glob("*.py"))
    }


def test_every_identity_column_reader_is_classified():
    classified = (
        set(CONVERTED_READERS) | set(SAFE_CONTEXT_READERS) | set(RAW_READER_ALLOWLIST)
    )
    overlap = set(CONVERTED_READERS) & set(RAW_READER_ALLOWLIST)
    assert overlap == set(), overlap
    offenders = sorted(
        name
        for name, text in _engine_sources().items()
        if _reads_identity_columns(text) and name not in classified
    )
    assert offenders == [], (
        "unclassified raw identity reader(s): "
        f"{offenders}. Route them through identity_guard's effective view or add an "
        "explicit allowlist reason."
    )


def test_converted_readers_reference_a_shared_helper():
    sources = _engine_sources()
    missing = sorted(
        name
        for name in CONVERTED_READERS
        if not any(helper in sources[name] for helper in HELPER_NAMES)
    )
    assert missing == [], missing


def test_the_scanner_catches_a_new_raw_reader():
    sql_reader = (
        "def read(conn, run_id):\n"
        "    return conn.execute(\n"
        "        'SELECT full_identifier FROM drawing_identities WHERE run_id = ?',\n"
        "        (run_id,),\n"
        "    ).fetchall()\n"
    )
    star_reader = (
        "def read(store, run_id):\n"
        "    rows = store.db.conn.execute("
        "'SELECT * FROM drawing_identities WHERE run_id = ?', (run_id,))\n"
        "    return [row['normalized_identifier'] for row in rows]\n"
    )
    api_reader = (
        "def read(store, run_id, page):\n"
        "    row = store.get_identity_for_page(run_id, page)\n"
        "    return row['titleblock_identifier'] if row else None\n"
    )
    clean = "def read(conn):\n    return conn.execute('SELECT page_uid FROM pages').fetchall()\n"
    assert _reads_identity_columns(sql_reader)
    assert _reads_identity_columns(star_reader)
    assert _reads_identity_columns(api_reader)
    assert not _reads_identity_columns(clean)


def test_the_shared_helpers_blank_a_rejected_row(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-helper")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")

    rows = identity_guard.effective_identity_rows(db.conn, run_id)
    assert len(rows) == 1
    assert rows[0]["full_identifier"] is None
    assert rows[0]["normalized_identifier"] is None
    assert rows[0]["titleblock_identifier"] is None
    assert rows[0]["identifier_source"] == "none"
    assert identity_guard.guard_reason(rows[0]) is not None

    by_page = identity_guard.effective_identifier_by_page(db.conn, run_id)
    assert by_page == {uid: None}


def test_drawing_model_identity_is_the_effective_view(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-model")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    identity = drawing_model._identity(IndexStore(db), run_id, uid)
    assert identity is not None
    assert identity.full_identifier is None
    assert identity.titleblock_identifier is None
    assert identity.agreement == "none"


def test_reporting_identity_rows_are_the_effective_view(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-reporting")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    rows = reporting._identity_rows(db, run_id)
    assert len(rows) == 1
    assert rows[0]["full_identifier"] is None
    assert rows[0]["agreement"] == "none"
    assert "evidence_json" not in rows[0]


def test_review_contract_inventory_identifier_is_the_effective_view(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-inventory")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    inventory = review_contract._inventory(db, run_id)
    identifiers = [
        item.get("drawing_identifier") for item in inventory.get("files", [])
    ]
    assert "A-101" not in identifiers


def test_cross_drawing_node_has_no_rejected_number(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-graph")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    graph = cross_drawing.build_cross_drawing_graph(db, run_id)
    nodes = [node for node in graph.drawings if node.page_uid == uid]
    assert len(nodes) == 1
    assert nodes[0].identifier is None
    assert nodes[0].normalized_identifier is None


def test_coverage_counts_a_rejected_number_as_no_number(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-coverage")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    summary = analysis_coverage.build_coverage_summary(db, run_id, task_complete=True)
    block = summary.identity_coverage
    assert block["guard_rejected_pages"] == 1
    assert block["drawing_pages_with_identifier"] == 0
    assert block["pages_without_drawing_number"] >= 1


def test_visual_controller_known_identifiers_exclude_a_rejected_number(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-visual")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    controller = object.__new__(visual_controller.VisualController)
    controller.index_store = IndexStore(db)
    assert "A-101" not in controller._known_identifiers(run_id)


def test_semantic_verification_identity_is_the_effective_view(tmp_path):
    db, run_id, uid = _indexed(tmp_path, run_id="run-8j-semantic")
    _make_ocr_gate_failed(db, run_id, uid, "A-101")
    context = semantic_corroboration._VerifyContext(db, run_id)
    row = context.identity(uid)
    assert row is not None
    assert row["full_identifier"] is None
    assert (
        semantic_corroboration._page_resolves_to(context, uid, "A101") is False
    )
