"""SQLite persistence for the BIM drawing ingestion engine.

Design notes
------------
* **Content identity is separated from run membership.** ``source_files`` and
  ``pages`` are keyed by content hash / content-derived page id, so identical
  PDF content can be reused across runs. ``run_files`` / ``run_pages`` record
  which of those identities belong to a specific analysis run.
* **Runs are isolated.** Every extraction artifact is reachable via a single
  ``run_id``; no query mixes runs implicitly.
* **Transactions.** Page extraction is written atomically: child rows are
  replaced and the page/run-page state updated in one transaction, so a crash
  can never record a partially written page as successful.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import time
import zlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from . import performance

from .constants import (
    LEGACY_TAGGED_GEOMETRY_VERSIONS,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
    PAGE_TERMINAL_STATES,
    RUN_CREATED,
    SCHEMA_VERSION,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
)

_SCHEMA_V1_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    run_id            TEXT PRIMARY KEY,
    created_at        TEXT NOT NULL,
    started_at        TEXT,
    completed_at      TEXT,
    source_root       TEXT NOT NULL,
    source_root_hash  TEXT,
    status            TEXT NOT NULL,
    engine_version    TEXT NOT NULL,
    schema_version    INTEGER NOT NULL,
    min_native_text_chars INTEGER NOT NULL,
    notes             TEXT,
    total_files       INTEGER NOT NULL DEFAULT 0,
    total_pages       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS source_files (
    sha256            TEXT PRIMARY KEY,
    size_bytes         INTEGER NOT NULL,
    page_count         INTEGER,
    pdf_format         TEXT,
    is_pdf             INTEGER,
    is_encrypted       INTEGER,
    needs_pass         INTEGER,
    title              TEXT,
    author             TEXT,
    subject            TEXT,
    keywords           TEXT,
    creator            TEXT,
    producer           TEXT,
    creation_date      TEXT,
    mod_date           TEXT,
    metadata_json      TEXT,
    first_seen_at      TEXT NOT NULL,
    validation_status  TEXT NOT NULL,
    validation_error   TEXT
);

CREATE TABLE IF NOT EXISTS pages (
    page_uid           TEXT PRIMARY KEY,
    sha256             TEXT NOT NULL REFERENCES source_files(sha256),
    page_index         INTEGER NOT NULL,
    width_pt           REAL,
    height_pt          REAL,
    media_x0 REAL, media_y0 REAL, media_x1 REAL, media_y1 REAL,
    crop_x0  REAL, crop_y0  REAL, crop_x1  REAL, crop_y1  REAL,
    rect_x0  REAL, rect_y0  REAL, rect_x1  REAL, rect_y1  REAL,
    rotation           INTEGER,
    coord_origin       TEXT NOT NULL DEFAULT 'top-left',
    coord_unit         TEXT NOT NULL DEFAULT 'pt',
    extraction_status  TEXT NOT NULL,
    requires_alternative INTEGER NOT NULL DEFAULT 0,
    char_count         INTEGER NOT NULL DEFAULT 0,
    text_block_count   INTEGER NOT NULL DEFAULT 0,
    text_line_count    INTEGER NOT NULL DEFAULT 0,
    span_count         INTEGER NOT NULL DEFAULT 0,
    image_block_count  INTEGER NOT NULL DEFAULT 0,
    warnings           TEXT,
    extracted_at       TEXT,
    extraction_ms      INTEGER,
    UNIQUE(sha256, page_index)
);
CREATE INDEX IF NOT EXISTS idx_pages_sha ON pages(sha256);

CREATE TABLE IF NOT EXISTS text_blocks (
    block_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    page_uid    TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    block_no    INTEGER NOT NULL,
    block_type  INTEGER NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    image_width INTEGER, image_height INTEGER
);
CREATE INDEX IF NOT EXISTS idx_blocks_page ON text_blocks(page_uid);

CREATE TABLE IF NOT EXISTS text_lines (
    line_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    page_uid    TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    block_no    INTEGER NOT NULL,
    line_no     INTEGER NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    span_count  INTEGER,
    wmode       INTEGER,
    direction_x REAL, direction_y REAL
);
CREATE INDEX IF NOT EXISTS idx_lines_page ON text_lines(page_uid);

CREATE TABLE IF NOT EXISTS text_spans (
    span_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    page_uid    TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    block_no    INTEGER NOT NULL,
    line_no     INTEGER NOT NULL,
    span_no     INTEGER NOT NULL,
    text        TEXT NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    origin_x REAL, origin_y REAL,
    font        TEXT,
    size        REAL,
    flags       INTEGER,
    color       INTEGER,
    ascender    REAL,
    descender   REAL,
    direction_x REAL, direction_y REAL,
    bidi        INTEGER,
    char_count  INTEGER
);
CREATE INDEX IF NOT EXISTS idx_spans_page ON text_spans(page_uid);

CREATE TABLE IF NOT EXISTS run_files (
    run_file_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL REFERENCES runs(run_id),
    rel_path     TEXT NOT NULL,
    sha256       TEXT REFERENCES source_files(sha256),
    size_bytes   INTEGER,
    mtime        REAL,
    page_count   INTEGER,
    status       TEXT NOT NULL,
    discovered_at TEXT NOT NULL,
    first_error  TEXT,
    UNIQUE(run_id, rel_path)
);
CREATE INDEX IF NOT EXISTS idx_run_files_run ON run_files(run_id);

CREATE TABLE IF NOT EXISTS run_pages (
    run_page_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL REFERENCES runs(run_id),
    run_file_id  INTEGER NOT NULL REFERENCES run_files(run_file_id),
    page_uid     TEXT NOT NULL REFERENCES pages(page_uid),
    page_index   INTEGER NOT NULL,
    status       TEXT NOT NULL,
    reused       INTEGER NOT NULL DEFAULT 0,
    attempts     INTEGER NOT NULL DEFAULT 0,
    claimed_at   TEXT,
    completed_at TEXT,
    error_count  INTEGER NOT NULL DEFAULT 0,
    UNIQUE(run_id, page_uid)
);
CREATE INDEX IF NOT EXISTS idx_run_pages_run ON run_pages(run_id, status);

CREATE TABLE IF NOT EXISTS processing_errors (
    error_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL REFERENCES runs(run_id),
    run_file_id  INTEGER,
    page_uid     TEXT,
    page_index   INTEGER,
    stage        TEXT NOT NULL,
    error_type   TEXT NOT NULL,
    message      TEXT NOT NULL,
    traceback    TEXT,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_errors_run ON processing_errors(run_id);

CREATE TABLE IF NOT EXISTS run_events (
    event_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id    TEXT NOT NULL REFERENCES runs(run_id),
    ts        TEXT NOT NULL,
    kind      TEXT NOT NULL,
    detail    TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_run ON run_events(run_id);
"""

# ---------------------------------------------------------------------------
# Schema v2 — Phase 2 drawing intelligence.
#
# Design notes
# ------------
# * **Layered, not merged.** Original PDF extraction (v1 tables), structured
#   technical extraction (identity/fields/groups/markers/references) and
#   relationship resolution (nodes/edges) are separate layers. Derived rows can
#   be regenerated from the preserved ``text_spans`` without re-extracting PDFs.
# * **Stable evidence addresses.** Evidence is stored by the stable
#   (page_uid, block_no, line_no, span_no) address plus the exact bbox, so it
#   survives a re-extraction that reassigns ``span_id`` values.
# * **Run-scoped everywhere.** Every row carries ``run_id`` so different
#   analysis runs can never form links with each other.
# * **Deterministic keys.** ``*_key`` columns hold a content hash that is used
#   for UNIQUE constraints, making reindexing idempotent.
# ---------------------------------------------------------------------------
_SCHEMA_V2_SQL = """
CREATE TABLE IF NOT EXISTS index_states (
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    page_uid      TEXT NOT NULL REFERENCES pages(page_uid),
    status        TEXT NOT NULL,
    rule_version  TEXT NOT NULL,
    attempts      INTEGER NOT NULL DEFAULT 0,
    identity_count   INTEGER NOT NULL DEFAULT 0,
    group_count      INTEGER NOT NULL DEFAULT 0,
    marker_count     INTEGER NOT NULL DEFAULT 0,
    reference_count  INTEGER NOT NULL DEFAULT 0,
    claimed_at    TEXT,
    indexed_at    TEXT,
    error         TEXT,
    PRIMARY KEY (run_id, page_uid)
);
CREATE INDEX IF NOT EXISTS idx_index_states_status ON index_states(run_id, status);

CREATE TABLE IF NOT EXISTS index_run_meta (
    run_id        TEXT PRIMARY KEY REFERENCES runs(run_id),
    rule_version  TEXT NOT NULL,
    profile       TEXT NOT NULL,
    started_at    TEXT,
    completed_at  TEXT,
    status        TEXT NOT NULL,
    digest        TEXT,
    notes         TEXT
);

CREATE TABLE IF NOT EXISTS drawing_identities (
    identity_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id               TEXT NOT NULL REFERENCES runs(run_id),
    page_uid             TEXT NOT NULL REFERENCES pages(page_uid),
    identity_key         TEXT NOT NULL,
    full_identifier      TEXT,
    normalized_identifier TEXT,
    filename_identifier  TEXT,
    titleblock_identifier TEXT,
    identifier_source    TEXT NOT NULL,
    agreement            TEXT NOT NULL,
    drawing_title        TEXT,
    drawing_type         TEXT,
    drawing_category     TEXT,
    discipline           TEXT,
    revision_issue       TEXT,
    scale                TEXT,
    confidence           REAL,
    evidence_json        TEXT,
    method               TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    created_at           TEXT NOT NULL,
    UNIQUE(run_id, page_uid, identity_key)
);
CREATE INDEX IF NOT EXISTS idx_ident_norm ON drawing_identities(run_id, normalized_identifier);
CREATE INDEX IF NOT EXISTS idx_ident_page ON drawing_identities(run_id, page_uid);

CREATE TABLE IF NOT EXISTS titleblock_fields (
    field_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    page_uid      TEXT NOT NULL REFERENCES pages(page_uid),
    identity_id   INTEGER REFERENCES drawing_identities(identity_id) ON DELETE CASCADE,
    field_key     TEXT NOT NULL,
    field_value   TEXT,
    label_text    TEXT,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    method        TEXT NOT NULL,
    confidence    REAL,
    field_key_hash TEXT NOT NULL,
    UNIQUE(run_id, page_uid, field_key_hash)
);
CREATE INDEX IF NOT EXISTS idx_tbfields_page ON titleblock_fields(run_id, page_uid);

CREATE TABLE IF NOT EXISTS text_groups (
    group_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    page_uid      TEXT NOT NULL REFERENCES pages(page_uid),
    group_key     TEXT NOT NULL,
    group_kind    TEXT NOT NULL,
    text          TEXT NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    member_count  INTEGER NOT NULL,
    method        TEXT NOT NULL,
    confidence    REAL,
    rule_version  TEXT NOT NULL,
    UNIQUE(run_id, page_uid, group_key)
);
CREATE INDEX IF NOT EXISTS idx_groups_page ON text_groups(run_id, page_uid);

CREATE TABLE IF NOT EXISTS evidence_anchors (
    anchor_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    page_uid      TEXT NOT NULL REFERENCES pages(page_uid),
    owner_type    TEXT NOT NULL,
    owner_key     TEXT NOT NULL,
    role          TEXT NOT NULL,
    block_no      INTEGER NOT NULL,
    line_no       INTEGER NOT NULL,
    span_no       INTEGER NOT NULL,
    anchor_text   TEXT NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    font          TEXT,
    size          REAL,
    anchor_key    TEXT NOT NULL,
    UNIQUE(run_id, anchor_key)
);
CREATE INDEX IF NOT EXISTS idx_anchors_owner ON evidence_anchors(run_id, owner_type, owner_key);
CREATE INDEX IF NOT EXISTS idx_anchors_page ON evidence_anchors(run_id, page_uid);

CREATE TABLE IF NOT EXISTS markers (
    marker_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    page_uid      TEXT NOT NULL REFERENCES pages(page_uid),
    marker_key    TEXT NOT NULL,
    marker_kind   TEXT NOT NULL,
    marker_label  TEXT,
    raw_text      TEXT,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    method        TEXT NOT NULL,
    confidence    REAL,
    rule_version  TEXT NOT NULL,
    UNIQUE(run_id, page_uid, marker_key)
);
CREATE INDEX IF NOT EXISTS idx_markers_page ON markers(run_id, page_uid);

CREATE TABLE IF NOT EXISTS "references" (
    reference_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT NOT NULL REFERENCES runs(run_id),
    page_uid          TEXT NOT NULL REFERENCES pages(page_uid),
    reference_key     TEXT NOT NULL,
    source_identity_id INTEGER REFERENCES drawing_identities(identity_id) ON DELETE SET NULL,
    marker_id         INTEGER REFERENCES markers(marker_id) ON DELETE SET NULL,
    reference_type    TEXT NOT NULL,
    raw_identifier    TEXT NOT NULL,
    normalized_identifier TEXT NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    context_text      TEXT,
    method            TEXT NOT NULL,
    confidence        REAL,
    is_self_reference INTEGER NOT NULL DEFAULT 0,
    resolution_status TEXT NOT NULL DEFAULT 'pending',
    resolved_target_page_uid TEXT,
    candidate_count   INTEGER NOT NULL DEFAULT 0,
    rule_version      TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    UNIQUE(run_id, page_uid, reference_key)
);
CREATE INDEX IF NOT EXISTS idx_refs_page ON "references"(run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_refs_status ON "references"(run_id, resolution_status);
CREATE INDEX IF NOT EXISTS idx_refs_norm ON "references"(run_id, normalized_identifier);

CREATE TABLE IF NOT EXISTS reference_candidates (
    candidate_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    reference_id  INTEGER NOT NULL REFERENCES "references"(reference_id) ON DELETE CASCADE,
    target_page_uid   TEXT NOT NULL,
    target_identity_id INTEGER REFERENCES drawing_identities(identity_id) ON DELETE CASCADE,
    match_kind    TEXT NOT NULL,
    match_score   REAL,
    evidence      TEXT
);
CREATE INDEX IF NOT EXISTS idx_refcand_ref ON reference_candidates(reference_id);

CREATE TABLE IF NOT EXISTS relationship_nodes (
    node_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    node_type     TEXT NOT NULL,
    node_key      TEXT NOT NULL,
    page_uid      TEXT,
    label         TEXT,
    attrs_json    TEXT,
    UNIQUE(run_id, node_type, node_key)
);
CREATE INDEX IF NOT EXISTS idx_nodes_run ON relationship_nodes(run_id, node_type);

CREATE TABLE IF NOT EXISTS relationship_edges (
    edge_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    edge_type     TEXT NOT NULL,
    src_node_id   INTEGER NOT NULL REFERENCES relationship_nodes(node_id) ON DELETE CASCADE,
    dst_node_id   INTEGER NOT NULL REFERENCES relationship_nodes(node_id) ON DELETE CASCADE,
    basis         TEXT NOT NULL,
    confidence    REAL,
    reference_id  INTEGER REFERENCES "references"(reference_id) ON DELETE SET NULL,
    edge_key      TEXT NOT NULL,
    evidence_json TEXT,
    UNIQUE(run_id, edge_key)
);
CREATE INDEX IF NOT EXISTS idx_edges_run ON relationship_edges(run_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_edges_src ON relationship_edges(run_id, src_node_id);
"""

# ---------------------------------------------------------------------------
# Schema v3 — Phase 3 deterministic discrepancy detection.
#
# Design notes
# ------------
# * **Detection is separate from evidence.** Findings never replace the source
#   evidence or the relationship graph; every finding points back at the exact
#   reference / marker / anchor rows that produced it.
# * **Rule evaluation is auditable.** ``rule_evaluations`` records, per rule and
#   scope, what was checked and what could not be checked (not-applicable,
#   insufficient, deferred). A rule that evaluated nothing must not look like it
#   covered the collection.
# * **Findings are stable and human-review-safe.** A finding is keyed by a
#   content-derived fingerprint unique per run; re-running detection updates
#   ``last_seen_detection_id`` but never overwrites a human review status.
# * **Run isolation.** Every row is scoped by ``run_id``; findings can never
#   link records from two runs.
# ---------------------------------------------------------------------------
_SCHEMA_V3_SQL = """
CREATE TABLE IF NOT EXISTS rule_definitions (
    rule_id        TEXT NOT NULL,
    rule_version   TEXT NOT NULL,
    category       TEXT NOT NULL,
    title_is       TEXT NOT NULL,
    description_is TEXT NOT NULL,
    default_severity TEXT NOT NULL,
    requires_json  TEXT,
    created_at     TEXT NOT NULL,
    PRIMARY KEY (rule_id, rule_version)
);

CREATE TABLE IF NOT EXISTS detection_runs (
    detection_id      TEXT PRIMARY KEY,
    run_id            TEXT NOT NULL REFERENCES runs(run_id),
    rule_set_version  TEXT NOT NULL,
    status            TEXT NOT NULL,
    started_at        TEXT,
    completed_at      TEXT,
    manifest_fingerprint TEXT,
    index_digest      TEXT,
    engine_version    TEXT NOT NULL,
    schema_version    INTEGER NOT NULL,
    notes             TEXT
);
CREATE INDEX IF NOT EXISTS idx_det_runs_run ON detection_runs(run_id, status);

CREATE TABLE IF NOT EXISTS detection_states (
    detection_id  TEXT NOT NULL REFERENCES detection_runs(detection_id) ON DELETE CASCADE,
    rule_id       TEXT NOT NULL,
    rule_version  TEXT NOT NULL,
    status        TEXT NOT NULL,
    claimed_at    TEXT,
    completed_at  TEXT,
    evaluated_count INTEGER NOT NULL DEFAULT 0,
    finding_count INTEGER NOT NULL DEFAULT 0,
    error         TEXT,
    PRIMARY KEY (detection_id, rule_id, rule_version)
);

CREATE TABLE IF NOT EXISTS rule_evaluations (
    evaluation_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    detection_id      TEXT NOT NULL REFERENCES detection_runs(detection_id) ON DELETE CASCADE,
    run_id            TEXT NOT NULL,
    rule_id           TEXT NOT NULL,
    rule_version      TEXT NOT NULL,
    scope_kind        TEXT NOT NULL,
    scope_key         TEXT NOT NULL,
    outcome           TEXT NOT NULL,
    records_examined  INTEGER NOT NULL DEFAULT 0,
    records_applicable INTEGER NOT NULL DEFAULT 0,
    reason            TEXT,
    details_json      TEXT,
    created_at        TEXT NOT NULL,
    UNIQUE(detection_id, rule_id, scope_kind, scope_key)
);
CREATE INDEX IF NOT EXISTS idx_rule_evals_det ON rule_evaluations(detection_id, rule_id);
CREATE INDEX IF NOT EXISTS idx_rule_evals_outcome ON rule_evaluations(run_id, rule_id, outcome);

CREATE TABLE IF NOT EXISTS findings (
    finding_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id           TEXT NOT NULL REFERENCES runs(run_id),
    detection_id     TEXT NOT NULL,
    first_seen_detection_id TEXT NOT NULL,
    last_seen_detection_id  TEXT NOT NULL,
    finding_fingerprint TEXT NOT NULL,
    group_key        TEXT,
    rule_id          TEXT NOT NULL,
    rule_version     TEXT NOT NULL,
    rule_set_version TEXT NOT NULL,
    category         TEXT NOT NULL,
    confidence       TEXT NOT NULL,
    severity         TEXT NOT NULL,
    machine_status   TEXT NOT NULL DEFAULT 'machine_detected',
    review_status    TEXT NOT NULL DEFAULT 'unreviewed',
    review_note      TEXT,
    reviewed_by      TEXT,
    reviewed_at      TEXT,
    title_is         TEXT NOT NULL,
    summary_is       TEXT NOT NULL,
    detail_is        TEXT NOT NULL,
    reviewer_action_is TEXT,
    uncertainty_is   TEXT,
    source_identifier TEXT,
    target_identifiers_json TEXT,
    comparison_json  TEXT,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL,
    UNIQUE(run_id, finding_fingerprint)
);
CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id, rule_id, severity);
CREATE INDEX IF NOT EXISTS idx_findings_det ON findings(detection_id);
CREATE INDEX IF NOT EXISTS idx_findings_group ON findings(run_id, group_key);
CREATE INDEX IF NOT EXISTS idx_findings_review ON findings(run_id, review_status);

CREATE TABLE IF NOT EXISTS finding_groups (
    group_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL REFERENCES runs(run_id),
    group_key     TEXT NOT NULL,
    rule_id       TEXT NOT NULL,
    category      TEXT NOT NULL,
    label_is      TEXT,
    member_count  INTEGER NOT NULL DEFAULT 0,
    UNIQUE(run_id, group_key)
);
CREATE INDEX IF NOT EXISTS idx_finding_groups_run ON finding_groups(run_id, rule_id);

CREATE TABLE IF NOT EXISTS finding_drawings (
    drawing_link_id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id      INTEGER NOT NULL REFERENCES findings(finding_id) ON DELETE CASCADE,
    relation        TEXT NOT NULL,
    ordinal         INTEGER NOT NULL DEFAULT 0,
    page_uid        TEXT,
    drawing_identifier TEXT,
    rel_path        TEXT
);
CREATE INDEX IF NOT EXISTS idx_finding_drawings ON finding_drawings(finding_id);

CREATE TABLE IF NOT EXISTS finding_evidence (
    evidence_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id    INTEGER NOT NULL REFERENCES findings(finding_id) ON DELETE CASCADE,
    side          TEXT NOT NULL,
    role          TEXT NOT NULL,
    ordinal       INTEGER NOT NULL DEFAULT 0,
    page_uid      TEXT,
    rel_path      TEXT,
    block_no      INTEGER,
    line_no       INTEGER,
    span_no       INTEGER,
    anchor_key    TEXT,
    reference_id  INTEGER,
    marker_id     INTEGER,
    target_identifier TEXT,
    anchor_text   TEXT NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    note          TEXT
);
CREATE INDEX IF NOT EXISTS idx_finding_evidence ON finding_evidence(finding_id, side);
"""

# ---------------------------------------------------------------------------
# Schema v4 — Phase 4 visual AI analysis.
#
# Design notes
# ------------
# * **Additive and non-destructive.** v4 only adds tables. Phase 1-3 rows are
#   never altered, dropped or rewritten, so an existing run stays fully
#   readable and the deterministic findings can be regenerated at any time.
# * **A new pass never overwrites an old one.** Every visual artifact is scoped
#   by ``visual_run_id``; changing the model or prompt starts a new pass and the
#   previous one remains intact.
# * **Human state is protected.** Visually discovered findings carry their own
#   ``review_status``; Phase 3 review columns are untouched by this layer.
# * **Evidence is anchored.** Observations point at a concrete ``visual_renders``
#   row (image + crop) and, where verifiable, at PDF coordinates, so every claim
#   can be traced back to a rendered region of the source drawing.
# ---------------------------------------------------------------------------
_SCHEMA_V4_SQL = """
CREATE TABLE IF NOT EXISTS visual_runs (
    visual_run_id        TEXT PRIMARY KEY,
    run_id               TEXT NOT NULL REFERENCES runs(run_id),
    phase                TEXT NOT NULL,
    status               TEXT NOT NULL,
    provider             TEXT,
    model                TEXT,
    model_version        TEXT,
    prompt_version       TEXT NOT NULL,
    response_schema_version TEXT NOT NULL,
    visual_rule_version  TEXT NOT NULL,
    visual_config_json   TEXT,
    manifest_fingerprint TEXT,
    index_digest         TEXT,
    detection_id         TEXT,
    engine_version       TEXT NOT NULL,
    schema_version       INTEGER NOT NULL,
    authorized           INTEGER NOT NULL DEFAULT 0,
    is_live              INTEGER NOT NULL DEFAULT 0,
    budget_json          TEXT,
    started_at           TEXT,
    completed_at         TEXT,
    notes                TEXT
);
CREATE INDEX IF NOT EXISTS idx_vruns_run ON visual_runs(run_id, status);

CREATE TABLE IF NOT EXISTS visual_model_configs (
    config_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    provider             TEXT NOT NULL,
    model                TEXT,
    model_version        TEXT,
    endpoint_host        TEXT,
    params_json          TEXT,
    prompt_version       TEXT NOT NULL,
    response_schema_version TEXT NOT NULL,
    capabilities_json    TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vconfig_run ON visual_model_configs(visual_run_id);

CREATE TABLE IF NOT EXISTS visual_tasks (
    task_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    task_kind            TEXT NOT NULL,
    page_uid             TEXT,
    target_page_uid      TEXT,
    finding_id           INTEGER,
    relationship_edge_id INTEGER,
    region_json          TEXT,
    context_json         TEXT,
    priority             INTEGER NOT NULL DEFAULT 100,
    status               TEXT NOT NULL,
    attempts             INTEGER NOT NULL DEFAULT 0,
    max_attempts         INTEGER NOT NULL DEFAULT 2,
    claimed_at           TEXT,
    completed_at         TEXT,
    error                TEXT,
    dedupe_key           TEXT NOT NULL,
    created_at           TEXT NOT NULL,
    UNIQUE(visual_run_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS idx_vtasks_run ON visual_tasks(visual_run_id, status);
CREATE INDEX IF NOT EXISTS idx_vtasks_page ON visual_tasks(visual_run_id, page_uid);
-- Supports the concurrent claim path's ordered pending lookup
-- (`WHERE visual_run_id=? AND status='pending' ORDER BY priority, task_id LIMIT 1`)
-- so a claim is an index seek rather than a filter-and-sort of the pending set.
CREATE INDEX IF NOT EXISTS idx_vtasks_claim
    ON visual_tasks(visual_run_id, status, priority, task_id);

CREATE TABLE IF NOT EXISTS visual_renders (
    render_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    task_id              INTEGER,
    page_uid             TEXT NOT NULL,
    render_kind          TEXT NOT NULL,
    dpi                  REAL,
    zoom                 REAL,
    crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL,
    page_x0 REAL, page_y0 REAL, page_x1 REAL, page_y1 REAL,
    page_width REAL, page_height REAL,
    rotation             INTEGER,
    cropbox_json         TEXT,
    mediabox_json        TEXT,
    img_width            INTEGER,
    img_height           INTEGER,
    image_sha256         TEXT,
    image_path           TEXT,
    approximate          INTEGER NOT NULL DEFAULT 0,
    transform_json       TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vrenders_run ON visual_renders(visual_run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_vrenders_sha ON visual_renders(visual_run_id, image_sha256);

CREATE TABLE IF NOT EXISTS visual_observations (
    observation_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    task_id              INTEGER,
    render_id            INTEGER,
    page_uid             TEXT NOT NULL,
    source_identifier    TEXT,
    observation_type     TEXT NOT NULL,
    view_label           TEXT,
    text_seen            TEXT,
    target_identifier    TEXT,
    target_page_uid      TEXT,
    region_json          TEXT,
    image_x0 REAL, image_y0 REAL, image_x1 REAL, image_y1 REAL,
    pdf_x0 REAL, pdf_y0 REAL, pdf_x1 REAL, pdf_y1 REAL,
    coordinate_approximate INTEGER NOT NULL DEFAULT 1,
    evidence_text        TEXT,
    comparison_json      TEXT,
    uncertainty          TEXT,
    confidence           TEXT,
    explanation_is       TEXT,
    requires_further_inspection INTEGER NOT NULL DEFAULT 0,
    provider             TEXT,
    model                TEXT,
    prompt_version       TEXT NOT NULL,
    response_schema_version TEXT NOT NULL,
    input_fingerprint    TEXT NOT NULL,
    validation_status    TEXT NOT NULL,
    validation_note      TEXT,
    observation_fingerprint TEXT NOT NULL,
    created_at           TEXT NOT NULL,
    UNIQUE(visual_run_id, observation_fingerprint)
);
CREATE INDEX IF NOT EXISTS idx_vobs_run ON visual_observations(visual_run_id, observation_type);
CREATE INDEX IF NOT EXISTS idx_vobs_page ON visual_observations(visual_run_id, page_uid);

CREATE TABLE IF NOT EXISTS visual_symbols (
    symbol_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    observation_id       INTEGER,
    page_uid             TEXT NOT NULL,
    symbol_kind          TEXT NOT NULL,
    label                TEXT,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    view_context         TEXT,
    confidence           TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vsymbols_run ON visual_symbols(visual_run_id, page_uid);

CREATE TABLE IF NOT EXISTS visual_evidence_anchors (
    anchor_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    observation_id       INTEGER,
    render_id            INTEGER,
    anchor_kind          TEXT NOT NULL,
    anchor_text          TEXT,
    image_x0 REAL, image_y0 REAL, image_x1 REAL, image_y1 REAL,
    pdf_x0 REAL, pdf_y0 REAL, pdf_x1 REAL, pdf_y1 REAL,
    approximate          INTEGER NOT NULL DEFAULT 1,
    validation_status    TEXT NOT NULL,
    anchor_key           TEXT NOT NULL,
    created_at           TEXT NOT NULL,
    UNIQUE(visual_run_id, anchor_key)
);
CREATE INDEX IF NOT EXISTS idx_vanc_run ON visual_evidence_anchors(visual_run_id, observation_id);

CREATE TABLE IF NOT EXISTS visual_model_responses (
    response_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    task_id              INTEGER,
    attempt              INTEGER NOT NULL DEFAULT 1,
    request_fingerprint  TEXT NOT NULL,
    provider             TEXT,
    model                TEXT,
    http_status          INTEGER,
    ok                   INTEGER NOT NULL DEFAULT 0,
    transport_status     TEXT,
    raw_response         TEXT,
    parsed_ok            INTEGER NOT NULL DEFAULT 0,
    validation_errors_json TEXT,
    usage_json           TEXT,
    latency_ms           INTEGER,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vresp_run ON visual_model_responses(visual_run_id, task_id);

CREATE TABLE IF NOT EXISTS visual_comparisons (
    comparison_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    comparison_kind      TEXT NOT NULL DEFAULT 'cross_drawing',
    source_page_uid      TEXT,
    target_page_uid      TEXT,
    relationship_edge_id INTEGER,
    both_sides_examined  INTEGER NOT NULL DEFAULT 0,
    outcome              TEXT NOT NULL,
    confidence           TEXT,
    explanation_is       TEXT,
    source_value         TEXT,
    target_value         TEXT,
    limitations_is       TEXT,
    observation_id       INTEGER,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vcmp_run ON visual_comparisons(visual_run_id, outcome);
CREATE INDEX IF NOT EXISTS idx_vcmp_pages ON visual_comparisons(visual_run_id, source_page_uid);

CREATE TABLE IF NOT EXISTS visual_assessments (
    assessment_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    finding_id           INTEGER NOT NULL,
    finding_fingerprint  TEXT NOT NULL,
    assessment           TEXT NOT NULL,
    confidence           TEXT,
    both_sides_examined  INTEGER NOT NULL DEFAULT 0,
    observation_id       INTEGER,
    explanation_is       TEXT,
    limitations_is       TEXT,
    source_evidence_json TEXT,
    target_evidence_json TEXT,
    provider             TEXT,
    model                TEXT,
    prompt_version       TEXT,
    created_at           TEXT NOT NULL,
    UNIQUE(visual_run_id, finding_id)
);
CREATE INDEX IF NOT EXISTS idx_vassess_run ON visual_assessments(run_id, finding_id);

CREATE TABLE IF NOT EXISTS visual_findings (
    visual_finding_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id         TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id                TEXT NOT NULL,
    fingerprint           TEXT NOT NULL,
    category              TEXT NOT NULL,
    confidence            TEXT,
    severity              TEXT,
    title_is              TEXT NOT NULL,
    summary_is            TEXT NOT NULL,
    detail_is             TEXT,
    reviewer_action_is    TEXT,
    uncertainty_is        TEXT,
    source_identifier     TEXT,
    source_page_uid       TEXT,
    target_identifiers_json TEXT,
    target_page_uids_json TEXT,
    comparison_json       TEXT,
    observation_id        INTEGER,
    provider              TEXT,
    model                 TEXT,
    prompt_version        TEXT,
    response_schema_version TEXT,
    review_status         TEXT NOT NULL DEFAULT 'unreviewed',
    review_note           TEXT,
    reviewed_by           TEXT,
    reviewed_at           TEXT,
    duplicate_of_finding_id INTEGER,
    duplicate_group_key   TEXT,
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL,
    UNIQUE(run_id, fingerprint)
);
CREATE INDEX IF NOT EXISTS idx_vfind_run ON visual_findings(run_id, category, severity);
CREATE INDEX IF NOT EXISTS idx_vfind_review ON visual_findings(run_id, review_status);

CREATE TABLE IF NOT EXISTS visual_usage (
    usage_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    task_id              INTEGER,
    provider             TEXT,
    model                TEXT,
    input_tokens         INTEGER,
    output_tokens        INTEGER,
    total_tokens         INTEGER,
    images               INTEGER,
    cost_estimate        REAL,
    currency             TEXT,
    raw_usage_json       TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vusage_run ON visual_usage(visual_run_id);

CREATE TABLE IF NOT EXISTS visual_task_errors (
    error_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    task_id              INTEGER,
    attempt              INTEGER,
    error_type           TEXT NOT NULL,
    message              TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_verr_run ON visual_task_errors(visual_run_id, task_id);

CREATE TABLE IF NOT EXISTS visual_coverage (
    coverage_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    scope_kind           TEXT NOT NULL,
    scope_key            TEXT NOT NULL,
    status               TEXT NOT NULL,
    detail_json          TEXT,
    updated_at           TEXT NOT NULL,
    UNIQUE(visual_run_id, scope_kind, scope_key)
);
CREATE INDEX IF NOT EXISTS idx_vcov_run ON visual_coverage(visual_run_id, status);

CREATE TABLE IF NOT EXISTS visual_links (
    link_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    source_page_uid      TEXT,
    target_identifier    TEXT,
    target_page_uid      TEXT,
    link_kind            TEXT NOT NULL,
    observation_id       INTEGER,
    confidence           TEXT,
    created_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vlinks_run ON visual_links(visual_run_id, source_page_uid);
"""

# v5 (Phase 4B.1): higher-resolution re-inspection regions. Kept in its own
# versioned step so opening a v4 database performs an explicit migration rather
# than the new table appearing as a side effect of the always-run schema script.
_SCHEMA_V5_SQL = """
CREATE TABLE IF NOT EXISTS visual_regions (
    region_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    page_uid             TEXT,
    task_id              INTEGER,
    observation_id       INTEGER,
    source              TEXT NOT NULL,          -- model_requested | quarantined_identifier | failed_tile
    reason               TEXT,
    pdf_x0 REAL, pdf_y0 REAL, pdf_x1 REAL, pdf_y1 REAL,
    image_x0 REAL, image_y0 REAL, image_x1 REAL, image_y1 REAL,
    status               TEXT NOT NULL,          -- required | resolved | unreadable | unsupported
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vregions_run ON visual_regions(visual_run_id, status);
"""

# v6 (Phase 4C.1): comparison reliability. Additive columns only; no table is
# dropped or rewritten. `visual_comparisons` gains the deterministic verdict,
# comparison type, disagreement status and rule identity; `visual_symbols`
# gains the short-label validation status. ALTER TABLE is used so an existing
# v5 database keeps every prior row.
_SCHEMA_V6_SQL = """
ALTER TABLE visual_comparisons ADD COLUMN comparison_type TEXT;
ALTER TABLE visual_comparisons ADD COLUMN deterministic_outcome TEXT;
ALTER TABLE visual_comparisons ADD COLUMN disagreement_status TEXT;
ALTER TABLE visual_comparisons ADD COLUMN deterministic_json TEXT;
ALTER TABLE visual_comparisons ADD COLUMN rule_version TEXT;
ALTER TABLE visual_symbols ADD COLUMN validation_status TEXT;
ALTER TABLE visual_symbols ADD COLUMN validation_note TEXT;
ALTER TABLE visual_symbols ADD COLUMN requires_further_inspection INTEGER NOT NULL DEFAULT 0;
"""

# v7 (Phase 4D.1): crop-aware, two-sided comparison. Additive columns only; no
# table is dropped or rewritten. `visual_observations` gains the structured
# element/property/value/unit/datum fields and the comparison side, so a per-side
# observation read from a targeted crop is persisted once and reused by the
# deterministic comparison layer. `visual_comparisons` gains the completeness
# record, the final comparison state, the linked observation ids, the source/
# target crop geometry and a bounded-follow-up flag. ALTER TABLE preserves every
# existing row.
_SCHEMA_V7_SQL = """
ALTER TABLE visual_observations ADD COLUMN comparison_type TEXT;
ALTER TABLE visual_observations ADD COLUMN element_identifier TEXT;
ALTER TABLE visual_observations ADD COLUMN property_name TEXT;
ALTER TABLE visual_observations ADD COLUMN unit TEXT;
ALTER TABLE visual_observations ADD COLUMN datum TEXT;
ALTER TABLE visual_observations ADD COLUMN normalized_value_json TEXT;
ALTER TABLE visual_observations ADD COLUMN comparison_group TEXT;
ALTER TABLE visual_observations ADD COLUMN comparison_role TEXT;
ALTER TABLE visual_comparisons ADD COLUMN comparison_state TEXT;
ALTER TABLE visual_comparisons ADD COLUMN completeness_json TEXT;
ALTER TABLE visual_comparisons ADD COLUMN source_observation_id INTEGER;
ALTER TABLE visual_comparisons ADD COLUMN target_observation_id INTEGER;
ALTER TABLE visual_comparisons ADD COLUMN followup_required INTEGER NOT NULL DEFAULT 0;
ALTER TABLE visual_comparisons ADD COLUMN source_region_json TEXT;
ALTER TABLE visual_comparisons ADD COLUMN target_region_json TEXT;
"""

# v8 (Phase 5C): human review workflow. Additive and non-destructive:
# * `findings` and `visual_findings` gain a `review_revision` counter (optimistic
#   concurrency for human writes); no existing row is altered beyond the default.
# * `review_events` is an append-only audit of every human review decision. It
#   never rewrites AI observations, never touches the source PDFs, never changes
#   a fingerprint, and it is enforced append-only by triggers so a prior decision
#   can never be erased — a correction appends a new event.
#
# The migration only adds a column and a table; every historical review value
# (review_status/review_note/reviewed_by/reviewed_at) is left exactly as-is.
_SCHEMA_V8_SQL = """
ALTER TABLE findings ADD COLUMN review_revision INTEGER NOT NULL DEFAULT 0;
ALTER TABLE visual_findings ADD COLUMN review_revision INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS review_events (
    event_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              TEXT NOT NULL REFERENCES runs(run_id),
    finding_kind        TEXT NOT NULL,
    finding_id          INTEGER NOT NULL,
    visual_run_id       TEXT,
    finding_fingerprint TEXT,
    previous_status     TEXT NOT NULL,
    new_status          TEXT NOT NULL,
    previous_note       TEXT,
    note                TEXT,
    reviewed_by         TEXT NOT NULL,
    reviewed_at         TEXT NOT NULL,
    expected_revision   INTEGER,
    resulting_revision  INTEGER NOT NULL,
    origin              TEXT NOT NULL,
    created_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_review_events_finding
    ON review_events(run_id, finding_kind, finding_id, event_id);
CREATE INDEX IF NOT EXISTS idx_review_events_run
    ON review_events(run_id, reviewed_at);

CREATE TRIGGER IF NOT EXISTS review_events_append_only_update
BEFORE UPDATE ON review_events
BEGIN
    SELECT RAISE(ABORT, 'review_events is append-only');
END;
CREATE TRIGGER IF NOT EXISTS review_events_append_only_delete
BEFORE DELETE ON review_events
BEGIN
    SELECT RAISE(ABORT, 'review_events is append-only');
END;
"""

# v9 (Phase 8): versioned Engineering Skills. Additive and non-destructive:
# * `visual_runs` records whether the run was created with the Engineering
#   Skills stage enabled. A run created *without* it (and every historical run)
#   keeps ``skills_enabled = 0`` and is never retroactively reprocessed by a
#   newer skill version on resume.
# * `visual_tasks`, `visual_observations`, `visual_findings` and
#   `visual_comparisons` gain the skill identifier/version that produced them, so
#   every analysis record is attributable to an exact skill version.
# * `visual_skill_runs` is a per-run provenance record for one deterministic
#   skill execution (inputs, counts, outcome). It never rewrites an observation
#   or a finding; a re-run is idempotent and appends at most one row per skill.
# No prior table is dropped or rewritten and every historical row is preserved.
_SCHEMA_V9_SQL = """
ALTER TABLE visual_runs ADD COLUMN skills_enabled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE visual_tasks ADD COLUMN skill_id TEXT;
ALTER TABLE visual_tasks ADD COLUMN skill_version TEXT;
ALTER TABLE visual_observations ADD COLUMN skill_id TEXT;
ALTER TABLE visual_observations ADD COLUMN skill_version TEXT;
ALTER TABLE visual_findings ADD COLUMN skill_id TEXT;
ALTER TABLE visual_findings ADD COLUMN skill_version TEXT;
ALTER TABLE visual_comparisons ADD COLUMN skill_id TEXT;
ALTER TABLE visual_comparisons ADD COLUMN skill_version TEXT;

CREATE TABLE IF NOT EXISTS visual_skill_runs (
    skill_run_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    visual_run_id        TEXT NOT NULL REFERENCES visual_runs(visual_run_id) ON DELETE CASCADE,
    run_id               TEXT NOT NULL,
    skill_id             TEXT NOT NULL,
    skill_version        TEXT NOT NULL,
    status               TEXT NOT NULL,
    parameters_json      TEXT,
    observations         INTEGER NOT NULL DEFAULT 0,
    comparisons          INTEGER NOT NULL DEFAULT 0,
    candidates           INTEGER NOT NULL DEFAULT 0,
    detail_json          TEXT,
    created_at           TEXT NOT NULL,
    completed_at         TEXT
);
CREATE INDEX IF NOT EXISTS idx_vskill_run ON visual_skill_runs(visual_run_id, skill_id);
"""

# Schema v10 — element-bound dimension geometry.
#
# * `page_geometry` preserves the compact subset of native vector primitives
#   (dashed segments and short extension-line ticks) that
#   the deterministic tagged-dimension extractor needs. It is zlib-compressed
#   JSON, one row per page, so an existing run can be re-indexed without
#   reopening the source PDFs and without storing a second copy of the drawing.
# * `dimension_chains` is the deterministic, versioned result: a printed
#   dimension chain bound to an explicit element mark, a closed dashed footprint,
#   extension ticks and a dashed leader. It never stores a conclusion, only the
#   source geometry and the admission/refusal state.
# No prior table/column is altered, dropped or rewritten.
_SCHEMA_V10_SQL = """
CREATE TABLE IF NOT EXISTS page_geometry (
    page_uid         TEXT PRIMARY KEY REFERENCES pages(page_uid) ON DELETE CASCADE,
    geometry_version TEXT NOT NULL,
    primitive_count  INTEGER NOT NULL,
    geometry_blob    BLOB NOT NULL,
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dimension_chains (
    chain_key        TEXT NOT NULL,
    run_id           TEXT NOT NULL,
    page_uid         TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    element_mark     TEXT NOT NULL,
    element_type     TEXT NOT NULL,
    property_name    TEXT NOT NULL,
    direction        TEXT NOT NULL,
    value            REAL NOT NULL,
    unit             TEXT NOT NULL,
    unit_basis       TEXT,
    scale            TEXT,
    footprint_json   TEXT NOT NULL,
    chain_json       TEXT NOT NULL,
    leader_json      TEXT,
    tag_bbox_json    TEXT,
    evidence_text    TEXT NOT NULL,
    validation_status TEXT NOT NULL,
    validation_note  TEXT,
    extractor_version TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    PRIMARY KEY (run_id, chain_key)
);
CREATE INDEX IF NOT EXISTS idx_dimchains_run_page ON dimension_chains(run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_dimchains_run_mark ON dimension_chains(run_id, element_mark, property_name);
"""

# Schema v11 — spatial candidate audit.
#
# Every explicit element mark that reaches the spatial engine is recorded with
# its stage: no footprint, footprint without a separate leader, ambiguous or
# nested footprint, footprint without a supported chain on both axes, or
# admitted/quarantined. This preserves the intermediate geometric observation
# without turning it into an engineering comparison. No prior table/row is
# altered or dropped.
_SCHEMA_V11_SQL = """
CREATE TABLE IF NOT EXISTS dimension_candidates (
    candidate_key    TEXT NOT NULL,
    run_id           TEXT NOT NULL,
    page_uid         TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    stage            TEXT NOT NULL,
    status           TEXT NOT NULL,
    element_mark     TEXT,
    reason           TEXT NOT NULL,
    candidate_json   TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    PRIMARY KEY (run_id, candidate_key)
);
CREATE INDEX IF NOT EXISTS idx_dimcandidates_run_page
    ON dimension_candidates(run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_dimcandidates_run_stage
    ON dimension_candidates(run_id, stage, status);
"""

# Schema v12 — general dimension-annotation evidence.
#
# Independently of an S-mark, leader, closed footprint or second axis, one row
# records a printed value, its reconstructed dimension line and terminations,
# the declared-scale check, every alternative, and the exact stage at which a
# candidate stopped. Stage C/D rows add a geometric footprint association or a
# type-level printed-note binding. No comparison table is written by this
# extractor. No prior table/column is altered, dropped or rewritten.
_SCHEMA_V12_SQL = """
CREATE TABLE IF NOT EXISTS dimension_annotations (
    annotation_key   TEXT NOT NULL,
    run_id           TEXT NOT NULL,
    page_uid         TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    stage            TEXT NOT NULL,
    status           TEXT NOT NULL,
    printed_text     TEXT NOT NULL,
    printed_value    REAL NOT NULL,
    orientation      TEXT NOT NULL,
    text_bbox_json   TEXT NOT NULL,
    dimension_line   REAL,
    boundary0        REAL,
    boundary1        REAL,
    span_pt          REAL,
    implied_mm_per_pt REAL,
    declared_scale_denominator INTEGER,
    scale_error      REAL,
    scale_agreement  INTEGER NOT NULL DEFAULT 0,
    termination_json TEXT NOT NULL,
    alternatives_json TEXT NOT NULL,
    association_json TEXT,
    note_binding_json TEXT,
    linkage_json     TEXT,
    property_name    TEXT,
    element_type     TEXT,
    identity_scope   TEXT,
    comparison_eligible INTEGER NOT NULL DEFAULT 0,
    reason           TEXT NOT NULL,
    evidence_json    TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    PRIMARY KEY (run_id, annotation_key)
);
CREATE INDEX IF NOT EXISTS idx_dimannotations_run_page
    ON dimension_annotations(run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_dimannotations_run_stage
    ON dimension_annotations(run_id, stage, status);
"""

# Schema v13 - view-local scale, unit and dimension semantics (Phase 19).
#
# Purely additive. `drawing_views` records the conservative view/declaration
# evidence used for an annotation. The annotation columns preserve the chosen
# view, applicable declarations, unit basis and notation/property status. No
# historical v12 row is dropped, rewritten or reinterpreted; existing rows
# receive only the documented defaults.
_SCHEMA_V13_SQL = """
CREATE TABLE IF NOT EXISTS drawing_views (
    view_key         TEXT NOT NULL,
    run_id           TEXT NOT NULL,
    page_uid         TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    view_index       INTEGER NOT NULL,
    heading          TEXT,
    heading_bbox_json TEXT,
    region_json      TEXT,
    region_basis     TEXT NOT NULL,
    scope            TEXT NOT NULL,
    scope_kind       TEXT NOT NULL,
    scale_declarations_json TEXT NOT NULL,
    applicable_scales_json TEXT NOT NULL,
    scale_status     TEXT NOT NULL,
    confidence       TEXT NOT NULL,
    references_json  TEXT NOT NULL,
    evidence_json    TEXT NOT NULL,
    detection_version TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    PRIMARY KEY (run_id, view_key)
);
CREATE INDEX IF NOT EXISTS idx_drawing_views_run_page
    ON drawing_views(run_id, page_uid);
CREATE INDEX IF NOT EXISTS idx_drawing_views_run_scale
    ON drawing_views(run_id, scale_status);

ALTER TABLE dimension_annotations ADD COLUMN view_key TEXT;
ALTER TABLE dimension_annotations ADD COLUMN view_assignment TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE dimension_annotations ADD COLUMN view_scale_status TEXT NOT NULL DEFAULT 'unresolved';
ALTER TABLE dimension_annotations ADD COLUMN applicable_scales_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE dimension_annotations ADD COLUMN scale_authority TEXT NOT NULL DEFAULT 'unresolved';
ALTER TABLE dimension_annotations ADD COLUMN printed_unit TEXT;
ALTER TABLE dimension_annotations ADD COLUMN unit_status TEXT NOT NULL DEFAULT 'unresolved';
ALTER TABLE dimension_annotations ADD COLUMN annotation_kind TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE dimension_annotations ADD COLUMN property_status TEXT NOT NULL DEFAULT 'unknown';
"""

# Schema v14 — offline OCR foundation (Stage 1).
#
# Purely additive. OCR observations live in their own tables and never overload
# the native `text_spans` table. Native extraction, identities, references,
# relationship edges, rules and findings are untouched. OCR output is raw
# evidence: no row here creates a drawing identity, graph edge or finding.
#
# `analysis_completeness` is an isolated read-coverage model. It is populated
# only by the experimental OCR path; it does not change the existing detection
# `complete` flag or the default V1/V2 pipeline.
_SCHEMA_V14_SQL = """
CREATE TABLE IF NOT EXISTS ocr_runs (
    run_id              TEXT PRIMARY KEY,
    analysis_run_id     TEXT REFERENCES runs(run_id) ON DELETE SET NULL,
    page_uid            TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256  TEXT NOT NULL,
    engine              TEXT NOT NULL,
    engine_version      TEXT NOT NULL,
    manifest_id         TEXT NOT NULL,
    model_sha256        TEXT NOT NULL,
    status              TEXT NOT NULL,
    started_at          TEXT NOT NULL,
    completed_at        TEXT,
    error               TEXT,
    region_count        INTEGER NOT NULL DEFAULT 0,
    line_count          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_ocr_runs_page
    ON ocr_runs(page_uid, started_at);
CREATE INDEX IF NOT EXISTS idx_ocr_runs_status
    ON ocr_runs(status);

CREATE TABLE IF NOT EXISTS ocr_regions (
    region_id            TEXT PRIMARY KEY,
    run_id               TEXT NOT NULL REFERENCES ocr_runs(run_id) ON DELETE CASCADE,
    page_uid             TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256   TEXT NOT NULL,
    region_key           TEXT NOT NULL,
    role                 TEXT NOT NULL,
    clip_json            TEXT NOT NULL,
    bbox_json            TEXT NOT NULL,
    rotation             INTEGER NOT NULL DEFAULT 0,
    dpi                  REAL NOT NULL,
    preprocessing        TEXT NOT NULL,
    preprocessing_version TEXT NOT NULL,
    render_id            TEXT NOT NULL,
    status               TEXT NOT NULL,
    attempts             INTEGER NOT NULL DEFAULT 0,
    error                TEXT,
    result_hash          TEXT,
    created_at           TEXT NOT NULL,
    completed_at         TEXT,
    UNIQUE(page_uid, region_key)
);
CREATE INDEX IF NOT EXISTS idx_ocr_regions_run
    ON ocr_regions(run_id, status);
CREATE INDEX IF NOT EXISTS idx_ocr_regions_page
    ON ocr_regions(page_uid, status);

CREATE TABLE IF NOT EXISTS ocr_lines (
    line_id                INTEGER PRIMARY KEY AUTOINCREMENT,
    region_id              TEXT NOT NULL REFERENCES ocr_regions(region_id) ON DELETE CASCADE,
    page_uid               TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256     TEXT NOT NULL,
    line_key               TEXT NOT NULL,
    line_index             INTEGER NOT NULL,
    raw_text               TEXT NOT NULL,
    normalized_text        TEXT NOT NULL DEFAULT '',
    polygon_json           TEXT NOT NULL,
    bbox_json              TEXT NOT NULL,
    pixel_polygon_json     TEXT NOT NULL,
    confidence             REAL NOT NULL,
    orientation            INTEGER NOT NULL DEFAULT 0,
    orientation_confidence REAL,
    engine                 TEXT NOT NULL,
    engine_version         TEXT NOT NULL,
    model_id               TEXT NOT NULL,
    model_sha256           TEXT NOT NULL,
    manifest_id            TEXT NOT NULL,
    preprocessing          TEXT NOT NULL,
    preprocessing_version  TEXT NOT NULL,
    render_id              TEXT NOT NULL,
    status                 TEXT NOT NULL DEFAULT 'observed',
    parent_observation_id  TEXT,
    created_at             TEXT NOT NULL,
    UNIQUE(region_id, line_key)
);
CREATE INDEX IF NOT EXISTS idx_ocr_lines_region
    ON ocr_lines(region_id, line_index);
CREATE INDEX IF NOT EXISTS idx_ocr_lines_page
    ON ocr_lines(page_uid, status);

CREATE TABLE IF NOT EXISTS ocr_hypotheses (
    hypothesis_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    region_id         TEXT NOT NULL REFERENCES ocr_regions(region_id) ON DELETE CASCADE,
    line_id           INTEGER REFERENCES ocr_lines(line_id) ON DELETE SET NULL,
    kind              TEXT NOT NULL,
    raw_text          TEXT NOT NULL,
    normalized_value  TEXT,
    alternatives_json TEXT NOT NULL DEFAULT '[]',
    confidence        REAL,
    status            TEXT NOT NULL,
    reason            TEXT,
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ocr_hypotheses_region
    ON ocr_hypotheses(region_id, kind, status);

CREATE TABLE IF NOT EXISTS ocr_cache (
    cache_key             TEXT PRIMARY KEY,
    source_file_sha256    TEXT NOT NULL,
    page_uid              TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    region_key            TEXT NOT NULL,
    bbox_hash             TEXT NOT NULL,
    rotation              INTEGER NOT NULL DEFAULT 0,
    dpi                   REAL NOT NULL,
    preprocessing         TEXT NOT NULL,
    preprocessing_version TEXT NOT NULL,
    engine                TEXT NOT NULL,
    engine_version        TEXT NOT NULL,
    manifest_id           TEXT NOT NULL,
    model_sha256          TEXT NOT NULL,
    params_hash           TEXT NOT NULL,
    result_json           TEXT NOT NULL,
    result_hash           TEXT NOT NULL,
    created_at            TEXT NOT NULL,
    last_used_at          TEXT NOT NULL,
    hit_count             INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_ocr_cache_page
    ON ocr_cache(page_uid, region_key);

CREATE TABLE IF NOT EXISTS analysis_completeness (
    page_uid                    TEXT PRIMARY KEY REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256          TEXT NOT NULL,
    native_complete             INTEGER NOT NULL,
    ocr_required                INTEGER NOT NULL,
    ocr_complete                INTEGER NOT NULL,
    regions_total               INTEGER NOT NULL DEFAULT 0,
    regions_completed           INTEGER NOT NULL DEFAULT 0,
    regions_unread              INTEGER NOT NULL DEFAULT 0,
    page_status                 TEXT NOT NULL,
    engineering_analysis_status TEXT NOT NULL DEFAULT 'not_evaluated',
    reasons_json                TEXT NOT NULL DEFAULT '[]',
    updated_at                  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analysis_completeness_status
    ON analysis_completeness(page_status);
"""

# Schema v15 — Stage 3 remediation: run-scoped coverage and OCR generations.
#
# Purely additive. The historical page-scoped `analysis_completeness` table is
# kept unchanged (apart from one defaulted column) as a legacy Stage 1 snapshot;
# Stage 3 coverage is written to `analysis_run_completeness` and is therefore
# isolated per analysis run. OCR regions gain a stable plan/model/render
# generation so superseded work stays auditable without polluting current
# coverage. Detection runs record the deduplicated selected rule set so a
# subset is never reported as a complete engineering evaluation.
_SCHEMA_V15_SQL = """
ALTER TABLE ocr_runs ADD COLUMN generation_id TEXT NOT NULL DEFAULT '';
ALTER TABLE ocr_regions ADD COLUMN generation_id TEXT NOT NULL DEFAULT '';
ALTER TABLE ocr_regions ADD COLUMN deskew_degrees REAL NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_ocr_regions_generation
    ON ocr_regions(page_uid, generation_id, status);
ALTER TABLE analysis_completeness ADD COLUMN identity_status TEXT NOT NULL DEFAULT 'not_evaluated';
ALTER TABLE detection_runs ADD COLUMN selected_rules_json TEXT;

CREATE TABLE IF NOT EXISTS analysis_run_completeness (
    analysis_run_id             TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    page_uid                    TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256          TEXT NOT NULL,
    generation_id               TEXT NOT NULL DEFAULT '',
    native_complete             INTEGER NOT NULL,
    ocr_required                INTEGER NOT NULL,
    ocr_complete                INTEGER NOT NULL,
    regions_total               INTEGER NOT NULL DEFAULT 0,
    regions_completed           INTEGER NOT NULL DEFAULT 0,
    regions_unread              INTEGER NOT NULL DEFAULT 0,
    page_status                 TEXT NOT NULL,
    identity_status             TEXT NOT NULL DEFAULT 'not_evaluated',
    engineering_analysis_status TEXT NOT NULL DEFAULT 'not_evaluated',
    reasons_json                TEXT NOT NULL DEFAULT '[]',
    updated_at                  TEXT NOT NULL,
    PRIMARY KEY (analysis_run_id, page_uid)
);
CREATE INDEX IF NOT EXISTS idx_analysis_run_completeness_status
    ON analysis_run_completeness(analysis_run_id, page_status);
CREATE INDEX IF NOT EXISTS idx_analysis_run_completeness_page
    ON analysis_run_completeness(page_uid);
"""

# Schema v16 — Stage 3 correctness/performance closure.
#
# Purely additive. Coverage is now written per analysis *pass*: the existing
# run-scoped row remains the latest-row pointer, and every pass is appended to
# ``analysis_run_pass_completeness`` so a same-run re-index can never inherit or
# erase an earlier pass's result. ``identity_applicability`` separates "no
# drawing identity was found" from "identity is not applicable to this
# non-drawing page". OCR regions record whether the bounded local blank/text
# pre-check inspected them, so a confidently blank region is auditable as
# inspected rather than silently unread. No prior table or row is rewritten.
_SCHEMA_V16_SQL = """
ALTER TABLE analysis_run_completeness ADD COLUMN pass_id TEXT NOT NULL DEFAULT '';
ALTER TABLE analysis_run_completeness ADD COLUMN identity_applicability TEXT NOT NULL DEFAULT 'not_evaluated';
ALTER TABLE analysis_run_completeness ADD COLUMN regions_inspected_no_text INTEGER NOT NULL DEFAULT 0;
ALTER TABLE analysis_run_completeness ADD COLUMN regions_no_text INTEGER NOT NULL DEFAULT 0;
ALTER TABLE analysis_completeness ADD COLUMN identity_applicability TEXT NOT NULL DEFAULT 'not_evaluated';
ALTER TABLE analysis_completeness ADD COLUMN regions_inspected_no_text INTEGER NOT NULL DEFAULT 0;
ALTER TABLE analysis_completeness ADD COLUMN regions_no_text INTEGER NOT NULL DEFAULT 0;

ALTER TABLE ocr_regions ADD COLUMN inspection_status TEXT NOT NULL DEFAULT 'not_inspected';
ALTER TABLE ocr_regions ADD COLUMN inspection_json TEXT;

CREATE TABLE IF NOT EXISTS analysis_run_passes (
    analysis_run_id     TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    pass_id             TEXT NOT NULL,
    feature_enabled     INTEGER NOT NULL DEFAULT 0,
    policy_version      TEXT NOT NULL DEFAULT '',
    status              TEXT NOT NULL DEFAULT 'running',
    started_at          TEXT NOT NULL,
    completed_at        TEXT,
    pages_evaluated     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (analysis_run_id, pass_id)
);
CREATE INDEX IF NOT EXISTS idx_analysis_run_passes_started
    ON analysis_run_passes(analysis_run_id, started_at);

CREATE TABLE IF NOT EXISTS analysis_run_pass_completeness (
    analysis_run_id             TEXT NOT NULL,
    pass_id                     TEXT NOT NULL,
    page_uid                    TEXT NOT NULL REFERENCES pages(page_uid) ON DELETE CASCADE,
    source_file_sha256          TEXT NOT NULL,
    generation_id               TEXT NOT NULL DEFAULT '',
    native_complete             INTEGER NOT NULL,
    ocr_required                INTEGER NOT NULL,
    ocr_complete                INTEGER NOT NULL,
    regions_total               INTEGER NOT NULL DEFAULT 0,
    regions_completed           INTEGER NOT NULL DEFAULT 0,
    regions_unread              INTEGER NOT NULL DEFAULT 0,
    regions_inspected_no_text   INTEGER NOT NULL DEFAULT 0,
    regions_no_text             INTEGER NOT NULL DEFAULT 0,
    page_status                 TEXT NOT NULL,
    identity_status             TEXT NOT NULL DEFAULT 'not_evaluated',
    identity_applicability      TEXT NOT NULL DEFAULT 'not_evaluated',
    engineering_analysis_status TEXT NOT NULL DEFAULT 'not_evaluated',
    reasons_json                TEXT NOT NULL DEFAULT '[]',
    updated_at                  TEXT NOT NULL,
    PRIMARY KEY (analysis_run_id, pass_id, page_uid),
    FOREIGN KEY (analysis_run_id, pass_id)
        REFERENCES analysis_run_passes(analysis_run_id, pass_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_analysis_run_pass_completeness_status
    ON analysis_run_pass_completeness(analysis_run_id, pass_id, page_status);
CREATE INDEX IF NOT EXISTS idx_analysis_run_pass_completeness_page
    ON analysis_run_pass_completeness(page_uid);

CREATE INDEX IF NOT EXISTS idx_ocr_regions_inspection
    ON ocr_regions(page_uid, generation_id, inspection_status);
"""

# Schema v17 — Stage 3 narrow closure.
#
# Purely additive. The live ``drawing_identities`` row is replaced whenever a
# page is re-indexed, so pass-scoped coverage history needs its own immutable
# identity/provenance snapshot. The snapshot is written by the pass that
# interpreted the page; a failed pass writes an explicit empty snapshot. Existing
# v16 rows keep NULL and are never rewritten; the coverage projection treats them
# through the documented compatibility path.
_SCHEMA_V17_SQL = """
ALTER TABLE analysis_run_completeness ADD COLUMN identity_snapshot_json TEXT;
ALTER TABLE analysis_run_pass_completeness ADD COLUMN identity_snapshot_json TEXT;
"""

# Schema v18 — Offline Core 2 universal input accountability.
#
# Purely additive. `run_inputs` records one durable row per selected input
# occurrence. It is deliberately separate from `run_files`: `run_files` remains
# the content/path registration used by the existing manifest and extraction
# pipeline, while `run_inputs` preserves occurrence identity even when two paths
# carry identical bytes or when an input is not a supported PDF at all.
# `run_input_pages` maps each occurrence onto the existing shared page evidence
# (`run_pages`). A duplicate-content occurrence therefore reuses the same
# evidence row without losing its own disposition. No prior row is rewritten.
_SCHEMA_V18_SQL = """
CREATE TABLE IF NOT EXISTS run_inputs (
    input_id                  TEXT PRIMARY KEY,
    run_id                    TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    ordinal                   INTEGER NOT NULL,
    rel_path                  TEXT NOT NULL,
    abs_path                  TEXT NOT NULL,
    kind                      TEXT NOT NULL,
    size_bytes                INTEGER,
    mtime                     REAL,
    sha256                    TEXT,
    status                    TEXT NOT NULL,
    disposition               TEXT NOT NULL,
    reason                    TEXT,
    content_duplicate_of_input_id TEXT,
    run_file_id               INTEGER,
    page_count                INTEGER NOT NULL DEFAULT 0,
    pages_discovered          INTEGER NOT NULL DEFAULT 0,
    pages_registered          INTEGER NOT NULL DEFAULT 0,
    pages_processed           INTEGER NOT NULL DEFAULT 0,
    pages_failed              INTEGER NOT NULL DEFAULT 0,
    created_at                TEXT NOT NULL,
    updated_at                TEXT NOT NULL,
    UNIQUE(run_id, ordinal)
);
CREATE INDEX IF NOT EXISTS idx_run_inputs_run_status
    ON run_inputs(run_id, status, ordinal);
CREATE INDEX IF NOT EXISTS idx_run_inputs_run_sha
    ON run_inputs(run_id, sha256);
CREATE INDEX IF NOT EXISTS idx_run_inputs_run_file
    ON run_inputs(run_id, run_file_id);

CREATE TABLE IF NOT EXISTS run_input_pages (
    input_id                  TEXT NOT NULL REFERENCES run_inputs(input_id) ON DELETE CASCADE,
    run_id                    TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    run_page_id               INTEGER,
    page_uid                  TEXT NOT NULL,
    page_index                INTEGER NOT NULL,
    disposition               TEXT NOT NULL,
    reused                    INTEGER NOT NULL DEFAULT 0,
    reason                    TEXT,
    updated_at                TEXT NOT NULL,
    PRIMARY KEY (input_id, page_index)
);
CREATE INDEX IF NOT EXISTS idx_run_input_pages_run
    ON run_input_pages(run_id, disposition);
CREATE INDEX IF NOT EXISTS idx_run_input_pages_uid
    ON run_input_pages(page_uid);
"""

_SCHEMA_SQL = _SCHEMA_V1_SQL + _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# Milliseconds a connection waits for the WAL write lock before giving up. With
# concurrent visual workers each write is a very short transaction, so this is
# generous headroom that turns lock contention into a wait, never a failed task.
_BUSY_TIMEOUT_MS = 30_000


def _iter_sql_statements(script: str) -> Iterator[str]:
    """Split a DDL script into complete statements.

    ``sqlite3.complete_statement`` understands semicolons inside ``CREATE
    TRIGGER ... BEGIN ... END;`` bodies, so trigger definitions are not split
    mid-body. This lets the schema be applied statement-by-statement on a single
    connection, inside one explicit transaction (which ``executescript`` cannot
    guarantee: it commits any pending transaction first and then runs in
    autocommit mode).
    """
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            if statement:
                yield statement
            buffer = ""
    tail = buffer.strip()
    if tail:
        yield tail


# Schema v19 — EV-15B bilingual engine text.
#
# Purely additive. `message_index` maps the SHA-256 of an exact Icelandic text
# (as stored in findings/visual_findings `*_is` columns) to the message document
# (catalogue key + params) that rendered it. Keying by the text means an English
# rendering can never be attached to different Icelandic text. Rows are
# append-only; historical findings simply have no row and stay Icelandic.
_SCHEMA_V19_SQL = """
CREATE TABLE IF NOT EXISTS message_index (
    text_sha256     TEXT PRIMARY KEY,
    msg_json        TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
"""


class BackupError(RuntimeError):
    """A verified pre-migration backup could not be created.

    The database was **not** migrated and the caller must not continue as if it
    had been. The original file is left at its pre-migration version so the
    migration can be retried or escalated by an operator. This extends
    ``RuntimeError`` because the storage layer has no dedicated error type of
    its own (the newer-schema refusal is also a ``RuntimeError``).
    """


class Database:
    """Thin, explicit SQLite wrapper. One connection, explicit transactions."""

    # Populated only when this object actually created a pre-migration backup.
    migration_backup_path: str | None = None
    migrated_from_version: int | None = None

    def __init__(self, db_path: str | Path, *, check_same_thread: bool = True):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Worker connections are created on one thread but closed by the
        # coordinator after the run; ``check_same_thread=False`` allows that
        # close. Each connection is still only ever *used* by a single thread at
        # a time (the worker), so this does not enable cross-thread sharing.
        self.conn = sqlite3.connect(
            str(self.db_path), isolation_level=None, check_same_thread=check_same_thread
        )
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.execute("PRAGMA synchronous = NORMAL")
        # Concurrency: multiple worker connections write short, serialized
        # transactions. Wait (rather than immediately raising "database is
        # locked") while another connection briefly holds the WAL write lock.
        # A single-connection run is unaffected (no contention is possible).
        self.conn.execute("PRAGMA busy_timeout = %d" % _BUSY_TIMEOUT_MS)

    @classmethod
    def open_worker(cls, db_path: str | Path) -> "Database":
        """Open a second connection to the **same** SQLite file for one worker.

        This is not a second database: it is the same file, the same schema and
        the same short ``BEGIN IMMEDIATE`` write transactions.  It exists because
        a ``sqlite3.Connection`` is thread-affine, so a bounded worker thread
        needs its own connection.  The file is already in WAL mode (the main
        connection set it before any worker started), so this deliberately does
        not issue ``PRAGMA journal_mode`` again: several workers issuing it
        concurrently would serialize on a schema lock for no benefit.
        """
        db = cls.__new__(cls)
        db.db_path = Path(db_path)
        db.conn = sqlite3.connect(str(db.db_path), isolation_level=None)
        db.conn.row_factory = sqlite3.Row
        db.conn.execute("PRAGMA foreign_keys = ON")
        db.conn.execute("PRAGMA busy_timeout = %d" % _BUSY_TIMEOUT_MS)
        db.conn.execute("PRAGMA synchronous = NORMAL")
        return db

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:  # pragma: no cover
            pass

    @classmethod
    def open_readonly(cls, db_path: str | Path) -> "Database":
        """Open an existing database strictly read-only, **without migration**.

        Uses a ``mode=ro`` SQLite URI and ``PRAGMA query_only``. The write-capable
        constructor (which forces the WAL journal mode and creates directories)
        and :meth:`init_schema` are never run, so a historical database is never
        migrated by a read and the file is left byte-for-byte unchanged. Any
        schema version opens; callers must degrade gracefully on missing
        features. Raises ``sqlite3.OperationalError`` if a read-only connection
        cannot be established (the caller must fail closed, never write instead).
        """
        path = Path(db_path)
        db = cls.__new__(cls)
        db.db_path = path
        conn = sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True, isolation_level=None
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        db.conn = conn
        return db

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    @contextmanager
    def transaction(self, immediate: bool = True) -> Iterator[sqlite3.Cursor]:
        profiled = performance.enabled()
        begin_started = time.perf_counter() if profiled else 0.0
        cur = self.conn.cursor()
        try:
            cur.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
        except Exception:
            if profiled:
                performance.record_transaction(
                    begin_wait_ms=(time.perf_counter() - begin_started) * 1000.0,
                    hold_ms=0.0,
                    failed=True,
                )
            cur.close()
            raise
        locked_at = time.perf_counter() if profiled else 0.0
        failed = False
        try:
            yield cur
            self.conn.commit()
            self._message_rows_in_flight = []
        except Exception:
            failed = True
            self.conn.rollback()
            # EV-15B: message rows written inside this rolled-back transaction were drained from
            # the process buffer; put them back so a retry persists them.
            in_flight = getattr(self, "_message_rows_in_flight", None)
            if in_flight:
                from .messages.core import requeue_pending

                requeue_pending(in_flight)
            self._message_rows_in_flight = []
            raise
        finally:
            cur.close()
            if profiled:
                performance.record_transaction(
                    begin_wait_ms=(locked_at - begin_started) * 1000.0,
                    hold_ms=(time.perf_counter() - locked_at) * 1000.0,
                    failed=failed,
                )

    def init_schema(self) -> None:
        # Version-driven: a fresh database is built once at the current version;
        # an existing database is only ever changed through an explicit migration.
        # Opening a database no longer re-runs the whole schema script, so no new
        # table appears as a side effect of a read-only command.
        try:
            current = self.get_meta("schema_version")
        except sqlite3.OperationalError:
            current = None  # brand-new file: meta table does not exist yet
        if current is None:
            # Build the whole current schema AND record the version in ONE atomic
            # transaction. An interrupted fresh build therefore leaves nothing
            # half-created (and no version stamp), so it is simply retried.
            self._apply_ddl(
                _SCHEMA_SQL + _SCHEMA_V5_SQL + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL
                + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL + _SCHEMA_V10_SQL
                + _SCHEMA_V11_SQL + _SCHEMA_V12_SQL
                + _SCHEMA_V13_SQL
                + _SCHEMA_V14_SQL
                + _SCHEMA_V15_SQL
                + _SCHEMA_V16_SQL
                + _SCHEMA_V17_SQL
                + _SCHEMA_V18_SQL
                + _SCHEMA_V19_SQL
                + self._version_stamp_sql()
            )
        else:
            version = int(current)
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {version} is newer than this engine "
                    f"supports ({SCHEMA_VERSION}). Refusing to open."
                )
            if version < SCHEMA_VERSION:
                self._migrate(version)
        self.conn.execute("PRAGMA user_version = %d" % SCHEMA_VERSION)
        # Idempotently ensure the claim-support index exists on databases created
        # before it was added. This is a purely additive, non-destructive index
        # (no data or version change) and is skipped on databases that predate the
        # ``visual_tasks`` table.
        try:
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_vtasks_claim "
                "ON visual_tasks(visual_run_id, status, priority, task_id)"
            )
        except sqlite3.OperationalError:
            pass

    @staticmethod
    def _version_stamp_sql() -> str:
        """The version stamp appended to a migration so it commits atomically."""
        return (
            "\nINSERT OR REPLACE INTO meta(key, value) VALUES('schema_version', "
            f"'{SCHEMA_VERSION}');\nPRAGMA user_version = {SCHEMA_VERSION};\n"
        )

    def _apply_ddl(
        self, script: str, *, backup_from_version: int | None = None
    ) -> None:
        """Apply a DDL script atomically and idempotently.

        When ``backup_from_version`` is given (an existing database is about to
        be migrated), a verified backup is written **inside** the same
        ``BEGIN IMMEDIATE`` lock, before the first DDL statement. Holding the
        migration lock across the backup means two processes that open the same
        old database cannot both back it up or both migrate it: the loser waits,
        re-reads the committed version, sees the winner's version and applies
        nothing. ``sqlite3.Connection.backup`` is taken from a separate source
        connection because backing up the transaction-holding connection itself
        blocks.

        ``sqlite3.executescript`` commits any pending transaction before it runs
        and then executes the statements in autocommit mode, so wrapping it in a
        transaction does **not** make the schema change atomic. Here the script is
        split into complete statements and executed on this connection inside a
        single explicit ``BEGIN IMMEDIATE ... COMMIT``, so an interrupted or
        failing migration rolls back completely and cannot leave a partial
        schema behind.

        ``ALTER TABLE ... ADD COLUMN`` statements that are already present are
        skipped, so a database left partially migrated by an older, non-atomic
        build is repaired instead of raising ``duplicate column name``. ``CREATE
        TABLE/INDEX/TRIGGER`` statements already use ``IF NOT EXISTS``.
        """
        statements = list(_iter_sql_statements(script))
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            backup_path: Path | None = None
            effective_from: int | None = None
            if backup_from_version is not None:
                backup_path, effective_from = self._prepare_migration_backup(
                    backup_from_version
                )
                if backup_path is None:
                    # Another process completed this migration while we waited
                    # for the write lock. It owns the backup; apply nothing.
                    self.conn.commit()
                    return
            for statement in statements:
                try:
                    self.conn.execute(statement)
                except sqlite3.OperationalError as exc:
                    if "duplicate column name" in str(exc).lower():
                        continue
                    raise
            self.conn.commit()
            if backup_path is not None:
                # Expose the result only after the migration committed.
                self.migration_backup_path = str(backup_path)
                self.migrated_from_version = effective_from
        except Exception:
            try:
                self.conn.rollback()
            except sqlite3.Error:  # pragma: no cover - defensive
                pass
            raise

    def _migrate(self, from_version: int) -> None:
        """Apply ordered migrations from ``from_version`` to SCHEMA_VERSION.

        Only additive, non-destructive migrations are allowed here: existing
        Phase 1 extraction rows (``text_spans`` and friends) must remain intact
        and readable after migration.

        Every required step and the final version bump are applied in a single
        atomic transaction, so an interruption leaves the database at its
        original version and the migration can be safely retried.
        """
        if from_version < 1:
            raise RuntimeError(f"Unsupported schema version: {from_version}")
        parts: list[str] = []
        if from_version < 2:
            # v2 only adds new tables; no v1 table is altered or dropped.
            parts.append(_SCHEMA_V2_SQL)
        if from_version < 3:
            # v3 only adds new tables; no v1/v2 table is altered or dropped.
            parts.append(_SCHEMA_V3_SQL)
        if from_version < 4:
            # v4 only adds new tables; no v1/v2/v3 table is altered or dropped.
            parts.append(_SCHEMA_V4_SQL)
        if from_version < 5:
            # v5 adds the visual_regions table only; no prior table is altered.
            parts.append(_SCHEMA_V5_SQL)
        if from_version < 6:
            # v6 adds comparison/symbol columns only; no prior table is dropped
            # or rewritten and every existing row is preserved.
            parts.append(_SCHEMA_V6_SQL)
        if from_version < 7:
            # v7 adds structured-observation and comparison-completeness columns
            # only; no prior table is dropped or rewritten.
            parts.append(_SCHEMA_V7_SQL)
        if from_version < 8:
            # v8 adds the human-review revision counter and the append-only
            # review_events audit table; no prior table/row is dropped, rewritten
            # or reinterpreted and every historical review value is preserved.
            parts.append(_SCHEMA_V8_SQL)
        if from_version < 9:
            # v9 adds the Engineering Skills provenance columns and the
            # visual_skill_runs table; no prior table/row is dropped, rewritten or
            # reinterpreted. Historical visual runs keep skills_enabled = 0 and are
            # never retroactively reprocessed by a newer skill version.
            parts.append(_SCHEMA_V9_SQL)
        if from_version < 10:
            # v10 adds the geometry/chained-dimension tables only; no prior
            # table/row is dropped, rewritten or reinterpreted. Historical pages
            # simply have no geometry row until they are re-extracted.
            parts.append(_SCHEMA_V10_SQL)
        if from_version < 11:
            # v11 adds the candidate-audit table only. Historical chains and
            # refusals are preserved; no prior row is reinterpreted.
            parts.append(_SCHEMA_V11_SQL)
        if from_version < 12:
            # v12 adds the general dimension-annotation evidence table only.
            # It never writes a comparison and preserves every historical chain,
            # candidate and comparison row unchanged.
            parts.append(_SCHEMA_V12_SQL)
        if from_version < 13:
            # v13 adds view/scale/unit evidence only. Historical annotation
            # rows keep their original values and receive documented defaults
            # for the new columns; no comparison or chain is touched.
            parts.append(_SCHEMA_V13_SQL)
        if from_version < 14:
            # v14 adds the isolated OCR evidence, cache and read-completeness
            # tables only. No prior table, column or row is altered, dropped or
            # reinterpreted. The default pipeline never writes these tables.
            parts.append(_SCHEMA_V14_SQL)
        if from_version < 15:
            # v15 adds run-scoped completeness, OCR plan generations and the
            # detection selected-rule set. Existing rows are preserved verbatim;
            # the new columns have documented defaults. No historical coverage
            # row is attributed to a run it was not written for.
            parts.append(_SCHEMA_V15_SQL)
        if from_version < 16:
            # v16 adds pass-scoped coverage history, identity applicability
            # and recorded blank-region inspection. Every existing row is
            # preserved; new columns have documented defaults.
            parts.append(_SCHEMA_V16_SQL)
        if from_version < 17:
            # v17 adds pass-scoped identity/provenance snapshots only. Existing
            # coverage rows keep NULL; no row or coverage decision is rewritten.
            parts.append(_SCHEMA_V17_SQL)
        if from_version < 18:
            # v18 adds occurrence-level input accountability only. Historical
            # runs keep no occurrence rows and are projected through the explicit
            # legacy fallback; no prior table or row is rewritten.
            parts.append(_SCHEMA_V18_SQL)
        if from_version < 19:
            # v19 adds the message_index table only (EV-15B). Historical
            # findings have no row and stay Icelandic; no row is rewritten.
            parts.append(_SCHEMA_V19_SQL)
        self._apply_ddl(
            "".join(parts) + self._version_stamp_sql(),
            backup_from_version=from_version,
        )

    # -- pre-migration backup ---------------------------------------------
    def _prepare_migration_backup(
        self, from_version: int
    ) -> tuple[Path | None, int | None]:
        """Back up an old database under the migration lock.

        Returns ``(None, None)`` when another process already migrated the
        database while this one waited for ``BEGIN IMMEDIATE``; in that case the
        caller must not apply DDL or rotate the other process's backups.
        """
        try:
            row = self.conn.execute(
                "SELECT value FROM meta WHERE key = 'schema_version'"
            ).fetchone()
            current = int(row[0]) if row and row[0] is not None else None
        except (sqlite3.OperationalError, TypeError, ValueError):
            current = None
        if current is not None and current >= SCHEMA_VERSION:
            return None, None
        effective_from = current if current is not None else from_version
        return self._create_verified_migration_backup(effective_from), effective_from

    def _create_verified_migration_backup(self, from_version: int) -> Path:
        """Write, verify and rotate a pre-migration copy of this database."""
        db_path = self.db_path
        if str(db_path) in {":memory:", ""} or str(db_path).startswith("file:"):
            raise BackupError(
                f"cannot back up non-file database {db_path!r}; refusing to migrate"
            )
        logical_size = 0
        try:
            page_count = int(self.conn.execute("PRAGMA page_count").fetchone()[0] or 0)
            page_size = int(self.conn.execute("PRAGMA page_size").fetchone()[0] or 0)
            logical_size = page_count * page_size
        except (sqlite3.Error, TypeError, ValueError):
            logical_size = 0
        try:
            free_bytes = shutil.disk_usage(str(db_path.parent)).free
        except OSError as exc:
            raise BackupError(
                f"cannot determine free space beside {db_path}: {exc}"
            ) from exc
        if logical_size > 0 and free_bytes < int(logical_size * 1.2):
            raise BackupError(
                "insufficient free space for a pre-migration backup: "
                f"{free_bytes} bytes free, {int(logical_size * 1.2)} required "
                f"for a {logical_size}-byte database"
            )
        # ``meta.schema_version`` drives the migration. A historical database
        # may carry a stale or unstamped ``user_version``, so the backup is
        # verified against the source's actual captured value; it must reproduce
        # the pre-migration file, not an assumed version.
        source_user_version = self._user_version(self.conn)
        target = self._next_backup_path(from_version)
        try:
            self._copy_database_to(target)
        except BackupError:
            raise
        except Exception as exc:
            raise BackupError(
                f"pre-migration backup failed: {type(exc).__name__}: {exc}"
            ) from exc
        try:
            self._verify_backup(target, source_user_version)
        except BackupError:
            self._unlink_quiet(target)
            raise
        except Exception as exc:
            self._unlink_quiet(target)
            raise BackupError(
                "pre-migration backup verification failed: "
                f"{type(exc).__name__}: {exc}"
            ) from exc
        self._rotate_backups()
        return target

    def _open_backup_source(self) -> sqlite3.Connection:
        """A dedicated source connection for the pre-migration snapshot.

        It must be separate from ``self.conn``: backing up the connection that
        holds ``BEGIN IMMEDIATE`` blocks indefinitely.
        """
        return sqlite3.connect(str(self.db_path), isolation_level=None)

    def _copy_database_to(self, target: Path) -> None:
        """Copy the committed source database into a brand-new file.

        A target that already exists is never overwritten or deleted: the only
        file this method removes is one it created itself before failing.
        """
        if target.exists():
            raise BackupError(
                f"pre-migration backup target already exists: {target}"
            )
        source = self._open_backup_source()
        created = False
        try:
            backup = getattr(source, "backup", None)
            if callable(backup):
                destination = sqlite3.connect(str(target))
                created = True
                try:
                    backup(destination)
                finally:
                    destination.close()
                return
            # Fallback for a Python/SQLite build without the backup API. The
            # caller already holds the migration lock, so no other writer can
            # change the committed state this snapshot reads.
            try:
                source.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            except sqlite3.Error:
                pass
            created = True
            source.execute("VACUUM INTO ?", (str(target),))
        except BaseException:
            if created or target.exists():  # remove only this call's partial file
                self._unlink_quiet(target)
            raise
        finally:
            source.close()

    def _verify_backup(self, target: Path, expected_user_version: int) -> None:
        """Prove the backup is a readable, consistent pre-migration copy."""
        try:
            conn = sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)
        except sqlite3.Error as exc:
            raise BackupError(
                f"pre-migration backup is not readable: {exc}"
            ) from exc
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            integrity = row[0] if row else None
            if integrity != "ok":
                raise BackupError(
                    f"pre-migration backup failed integrity_check: {integrity!r}"
                )
            backup_user_version = self._user_version(conn)
            if backup_user_version != expected_user_version:
                raise BackupError(
                    "pre-migration backup user_version "
                    f"{backup_user_version} does not match the source "
                    f"user_version {expected_user_version}"
                )
            source_tables = self._table_names(self.conn)
            backup_tables = self._table_names(conn)
            if source_tables != backup_tables:
                raise BackupError(
                    "pre-migration backup table set differs from the source "
                    f"(missing={sorted(source_tables - backup_tables)}, "
                    f"extra={sorted(backup_tables - source_tables)})"
                )
            for table in sorted(source_tables):
                quoted = '"' + table.replace('"', '""') + '"'
                source_rows = self.conn.execute(
                    f"SELECT COUNT(*) FROM {quoted}"
                ).fetchone()[0]
                backup_rows = conn.execute(
                    f"SELECT COUNT(*) FROM {quoted}"
                ).fetchone()[0]
                if source_rows != backup_rows:
                    raise BackupError(
                        "pre-migration backup row count differs from the "
                        f"source for table {table!r}: "
                        f"{backup_rows} != {source_rows}"
                    )
        finally:
            conn.close()

    @staticmethod
    def _user_version(conn: sqlite3.Connection) -> int:
        try:
            return int(conn.execute("PRAGMA user_version").fetchone()[0] or 0)
        except (sqlite3.Error, TypeError, ValueError):  # pragma: no cover
            return 0

    @staticmethod
    def _table_names(conn: sqlite3.Connection) -> set[str]:
        return {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    def _next_backup_path(self, from_version: int) -> Path:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        base = f"{self.db_path.name}.pre-v{from_version}-{stamp}"
        candidate = self.db_path.with_name(f"{base}.bak")
        suffix = 0
        while candidate.exists():
            suffix += 1
            candidate = self.db_path.with_name(f"{base}-{suffix}.bak")
        return candidate

    def _rotate_backups(self) -> None:
        """Keep only the three newest backups belonging to this exact file."""
        pattern = re.compile(
            r"^"
            + re.escape(self.db_path.name)
            + r"\.pre-v\d+-(\d{8}T\d{6}Z)(?:-(\d+))?\.bak$"
        )
        try:
            entries = list(self.db_path.parent.iterdir())
        except OSError:  # pragma: no cover - defensive
            return
        candidates: list[tuple[str, int, Path]] = []
        for entry in entries:
            match = pattern.match(entry.name)
            if match is None:
                continue
            try:
                if not entry.is_file():
                    continue
            except OSError:  # pragma: no cover - defensive
                continue
            candidates.append((match.group(1), int(match.group(2) or 0), entry))
        candidates.sort(key=lambda item: (item[0], item[1]))
        for _, _, stale in candidates[:-3]:
            self._unlink_quiet(stale)

    @staticmethod
    def _unlink_quiet(path: Path) -> None:
        try:
            path.unlink()
        except OSError:  # pragma: no cover - defensive
            pass

    def integrity_check(self) -> str:
        row = self.conn.execute("PRAGMA integrity_check").fetchone()
        return row[0] if row else "unknown"

    # -- meta --------------------------------------------------------------
    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self.transaction() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)", (key, value)
            )

    # -- runs --------------------------------------------------------------
    def create_run(
        self,
        run_id: str,
        source_root: str,
        engine_version: str,
        min_native_text_chars: int,
        source_root_hash: str | None = None,
        notes: str | None = None,
    ) -> None:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT INTO runs (run_id, created_at, source_root, source_root_hash,
                    status, engine_version, schema_version, min_native_text_chars, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    utcnow(),
                    source_root,
                    source_root_hash,
                    RUN_CREATED,
                    engine_version,
                    SCHEMA_VERSION,
                    min_native_text_chars,
                    notes,
                ),
            )

    def get_run(self, run_id: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()

    def list_runs(self) -> list[sqlite3.Row]:
        return list(
            self.conn.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
        )

    _RUN_UPDATABLE = {
        "status",
        "started_at",
        "completed_at",
        "notes",
        "source_root_hash",
        "total_files",
        "total_pages",
    }

    def update_run(self, run_id: str, **fields: Any) -> None:
        bad = set(fields) - self._RUN_UPDATABLE
        if bad:
            raise ValueError(f"Cannot update run fields: {sorted(bad)}")
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.transaction() as cur:
            cur.execute(
                f"UPDATE runs SET {cols} WHERE run_id = ?",
                (*fields.values(), run_id),
            )

    def add_event(self, run_id: str, kind: str, detail: str | None = None) -> None:
        with self.transaction() as cur:
            cur.execute(
                "INSERT INTO run_events(run_id, ts, kind, detail) VALUES (?, ?, ?, ?)",
                (run_id, utcnow(), kind, detail),
            )

    def get_events(self, run_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_events WHERE run_id = ? ORDER BY event_id", (run_id,)
            ).fetchall()
        )

    # -- source files ------------------------------------------------------
    def has_source_file(self, sha256: str) -> bool:
        return (
            self.conn.execute(
                "SELECT 1 FROM source_files WHERE sha256 = ?", (sha256,)
            ).fetchone()
            is not None
        )

    def upsert_source_file(
        self,
        sha256: str,
        size_bytes: int,
        info: Any,
        validation_status: str,
        validation_error: str | None = None,
    ) -> None:
        """Insert a content identity if new; enrich metadata if it already exists."""
        meta = getattr(info, "metadata", {}) or {}
        now = utcnow()
        existing = self.conn.execute(
            "SELECT validation_status FROM source_files WHERE sha256 = ?", (sha256,)
        ).fetchone()
        if existing is None:
            with self.transaction() as cur:
                cur.execute(
                    """
                    INSERT INTO source_files (
                        sha256, size_bytes, page_count, pdf_format, is_pdf, is_encrypted,
                        needs_pass, title, author, subject, keywords, creator, producer,
                        creation_date, mod_date, metadata_json, first_seen_at,
                        validation_status, validation_error)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sha256,
                        size_bytes,
                        getattr(info, "page_count", None),
                        meta.get("format"),
                        int(bool(getattr(info, "is_pdf", False))),
                        int(bool(getattr(info, "is_encrypted", False))),
                        int(bool(getattr(info, "needs_pass", False))),
                        meta.get("title"),
                        meta.get("author"),
                        meta.get("subject"),
                        meta.get("keywords"),
                        meta.get("creator"),
                        meta.get("producer"),
                        meta.get("creationDate"),
                        meta.get("modDate"),
                        _json_dumps(meta),
                        now,
                        validation_status,
                        validation_error,
                    ),
                )
        elif existing["validation_status"] != validation_status:
            with self.transaction() as cur:
                cur.execute(
                    "UPDATE source_files SET validation_status = ?, validation_error = ? "
                    "WHERE sha256 = ?",
                    (validation_status, validation_error, sha256),
                )

    def get_source_file(self, sha256: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM source_files WHERE sha256 = ?", (sha256,)
        ).fetchone()

    # -- pages -------------------------------------------------------------
    def page_status(self, page_uid: str) -> str | None:
        row = self.conn.execute(
            "SELECT extraction_status FROM pages WHERE page_uid = ?", (page_uid,)
        ).fetchone()
        return row["extraction_status"] if row else None

    def ensure_page(self, page_uid: str, sha256: str, page_index: int) -> None:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO pages (page_uid, sha256, page_index, extraction_status)
                VALUES (?, ?, ?, ?)
                """,
                (page_uid, sha256, page_index, PAGE_PENDING),
            )

    def get_page(self, page_uid: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM pages WHERE page_uid = ?", (page_uid,)
        ).fetchone()

    def get_page_geometry(self, page_uid: str) -> tuple[dict[str, Any], ...]:
        """The preserved compact vector primitives for one page (read-only)."""
        row = self.conn.execute(
            "SELECT geometry_version, geometry_blob FROM page_geometry WHERE page_uid = ?",
            (page_uid,),
        ).fetchone()
        if row is None or row["geometry_blob"] is None:
            return ()
        if str(row["geometry_version"]) != TAGGED_DIMENSION_EXTRACTOR_VERSION:
            # Never reinterpret geometry captured by an older extractor. The
            # v10 extractor's subset (dashed strokes and extension ticks) remains
            # a valid *subset* for the S2 family, so it is accepted explicitly
            # rather than silently treated as absent. New solid-footprint
            # coverage requires a re-extraction.
            if str(row["geometry_version"]) not in LEGACY_TAGGED_GEOMETRY_VERSIONS:
                return ()
        import json

        try:
            decoded = json.loads(zlib.decompress(row["geometry_blob"]).decode("utf-8"))
        except (ValueError, zlib.error, UnicodeDecodeError):
            return ()
        if not isinstance(decoded, list):
            return ()
        return tuple(decoded)

    def get_page_geometry_version(self, page_uid: str) -> str | None:
        row = self.conn.execute(
            "SELECT geometry_version FROM page_geometry WHERE page_uid = ?",
            (page_uid,),
        ).fetchone()
        return str(row["geometry_version"]) if row else None

    def get_dimension_candidates(
        self, run_id: str, page_uid: str | None = None
    ) -> tuple[dict[str, Any], ...]:
        """Read the persisted spatial candidate audit (read-only)."""
        import json

        if page_uid is None:
            rows = self.conn.execute(
                "SELECT * FROM dimension_candidates WHERE run_id = ? "
                "ORDER BY stage, element_mark, candidate_key",
                (run_id,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM dimension_candidates WHERE run_id = ? AND page_uid = ? "
                "ORDER BY stage, element_mark, candidate_key",
                (run_id, page_uid),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            try:
                item["candidate"] = json.loads(item.pop("candidate_json") or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                item["candidate"] = {}
            out.append(item)
        return tuple(out)

    def get_dimension_annotations(
        self,
        run_id: str,
        page_uid: str | None = None,
        *,
        status: str | None = None,
        limit: int | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Read persisted general dimension-annotation evidence (read-only).

        Returns an empty tuple on a pre-v12 database rather than failing: a
        historical run simply has no annotation evidence.
        """
        import json

        clauses = ["run_id = ?"]
        params: list[Any] = [run_id]
        if page_uid is not None:
            clauses.append("page_uid = ?")
            params.append(page_uid)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        sql = (
            "SELECT * FROM dimension_annotations WHERE "
            + " AND ".join(clauses)
            + " ORDER BY page_uid, orientation, text_bbox_json, annotation_key"
        )
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        try:
            rows = self.conn.execute(sql, tuple(params)).fetchall()
        except sqlite3.OperationalError as exc:
            # A pre-v12 database has no annotation table. That is a valid
            # "no evidence" state, not a read failure. Any other schema defect
            # must surface instead of being reported as empty evidence.
            if "no such table" in str(exc).lower():
                return ()
            raise
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            for source, target in (
                ("text_bbox_json", "text_bbox"),
                ("termination_json", "termination"),
                ("alternatives_json", "alternatives"),
                ("association_json", "association"),
                ("note_binding_json", "note_binding"),
                ("linkage_json", "linkage"),
                ("evidence_json", "evidence"),
                ("applicable_scales_json", "applicable_scales"),
            ):
                raw = item.pop(source, None)
                try:
                    item[target] = json.loads(raw) if raw else None
                except (TypeError, ValueError, json.JSONDecodeError):
                    item[target] = None
            if not isinstance(item.get("applicable_scales"), list):
                item["applicable_scales"] = []
            item["scale_agreement"] = bool(item.get("scale_agreement"))
            item["comparison_eligible"] = bool(item.get("comparison_eligible"))
            out.append(item)
        return tuple(out)

    def get_drawing_views(
        self, run_id: str, page_uid: str | None = None
    ) -> tuple[dict[str, Any], ...]:
        """Read persisted view/scale evidence; empty on a pre-v13 database."""
        import json

        clauses = ["run_id = ?"]
        params: list[Any] = [run_id]
        if page_uid is not None:
            clauses.append("page_uid = ?")
            params.append(page_uid)
        sql = (
            "SELECT * FROM drawing_views WHERE "
            + " AND ".join(clauses)
            + " ORDER BY page_uid, view_index, view_key"
        )
        try:
            rows = self.conn.execute(sql, tuple(params)).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                return ()
            raise
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            for source, target in (
                ("heading_bbox_json", "heading_bbox"),
                ("region_json", "region"),
                ("scale_declarations_json", "scale_declarations"),
                ("applicable_scales_json", "applicable_scales"),
                ("references_json", "references"),
                ("evidence_json", "evidence"),
            ):
                raw = item.pop(source, None)
                try:
                    item[target] = json.loads(raw) if raw else None
                except (TypeError, ValueError, json.JSONDecodeError):
                    item[target] = None
            if not isinstance(item.get("applicable_scales"), list):
                item["applicable_scales"] = []
            out.append(item)
        return tuple(out)

    def get_pages_for_sha(self, sha256: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM pages WHERE sha256 = ? ORDER BY page_index", (sha256,)
            ).fetchall()
        )

    def save_page_extraction(
        self,
        page_uid: str,
        geometry: dict[str, Any],
        status: str,
        requires_alternative: bool,
        warnings: list[str],
        blocks: Iterable[Any],
        lines: Iterable[Any],
        spans: Iterable[Any],
        extraction_ms: int,
        vector_geometry: Iterable[Any] | None = None,
        geometry_version: str = TAGGED_DIMENSION_EXTRACTOR_VERSION,
    ) -> None:
        """Atomically replace all extracted content for one page."""
        now = utcnow()
        vector_geometry = tuple(vector_geometry or ())
        with self.transaction() as cur:
            cur.execute("DELETE FROM text_spans WHERE page_uid = ?", (page_uid,))
            cur.execute("DELETE FROM text_lines WHERE page_uid = ?", (page_uid,))
            cur.execute("DELETE FROM text_blocks WHERE page_uid = ?", (page_uid,))
            cur.execute("DELETE FROM page_geometry WHERE page_uid = ?", (page_uid,))

            cur.executemany(
                """
                INSERT INTO text_blocks (page_uid, block_no, block_type, x0, y0, x1, y1,
                    image_width, image_height)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        page_uid, b.block_no, b.block_type, b.x0, b.y0, b.x1, b.y1,
                        b.image_width, b.image_height,
                    )
                    for b in blocks
                ],
            )
            cur.executemany(
                """
                INSERT INTO text_lines (page_uid, block_no, line_no, x0, y0, x1, y1,
                    span_count, wmode, direction_x, direction_y)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        page_uid, l.block_no, l.line_no, l.x0, l.y0, l.x1, l.y1,
                        l.span_count, l.wmode, l.direction_x, l.direction_y,
                    )
                    for l in lines
                ],
            )
            cur.executemany(
                """
                INSERT INTO text_spans (page_uid, block_no, line_no, span_no, text,
                    x0, y0, x1, y1, origin_x, origin_y, font, size, flags, color,
                    ascender, descender, direction_x, direction_y, bidi, char_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        page_uid, s.block_no, s.line_no, s.span_no, s.text,
                        s.x0, s.y0, s.x1, s.y1, s.origin_x, s.origin_y, s.font,
                        s.size, s.flags, s.color, s.ascender, s.descender,
                        s.direction_x, s.direction_y, s.bidi, s.char_count,
                    )
                    for s in spans
                ],
            )
            # A rotated page always records the current geometry version, even
            # when the page has no retained vector primitives. Otherwise "no
            # geometry" cannot be distinguished from legacy extraction that
            # deliberately skipped every rotated page, and the page would be
            # re-queued on every run.
            try:
                page_rotation = int(geometry.get("rotation") or 0)
            except (TypeError, ValueError):
                page_rotation = 0
            if vector_geometry or page_rotation:
                cur.execute(
                    """
                    INSERT INTO page_geometry
                        (page_uid, geometry_version, primitive_count, geometry_blob, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        page_uid,
                        geometry_version,
                        len(vector_geometry),
                        zlib.compress(
                            _json_dumps(vector_geometry).encode("utf-8"), 6
                        ),
                        now,
                    ),
                )
            cur.execute(
                """
                UPDATE pages SET
                    width_pt = ?, height_pt = ?,
                    media_x0 = ?, media_y0 = ?, media_x1 = ?, media_y1 = ?,
                    crop_x0 = ?, crop_y0 = ?, crop_x1 = ?, crop_y1 = ?,
                    rect_x0 = ?, rect_y0 = ?, rect_x1 = ?, rect_y1 = ?,
                    rotation = ?,
                    extraction_status = ?, requires_alternative = ?,
                    char_count = ?, text_block_count = ?, text_line_count = ?,
                    span_count = ?, image_block_count = ?, warnings = ?,
                    extracted_at = ?, extraction_ms = ?
                WHERE page_uid = ?
                """,
                (
                    geometry["width_pt"], geometry["height_pt"],
                    *geometry["mediabox"], *geometry["cropbox"], *geometry["rect"],
                    geometry["rotation"],
                    status, int(requires_alternative),
                    geometry["char_count"], geometry["text_block_count"],
                    geometry["text_line_count"], geometry["span_count"],
                    geometry["image_block_count"],
                    _json_dumps(warnings) if warnings else None,
                    now, extraction_ms, page_uid,
                ),
            )

    def mark_page_failed(self, page_uid: str) -> None:
        with self.transaction() as cur:
            cur.execute(
                "UPDATE pages SET extraction_status = ? WHERE page_uid = ?",
                (PAGE_FAILED, page_uid),
            )

    def mark_page_processing(self, page_uid: str) -> None:
        with self.transaction() as cur:
            cur.execute(
                "UPDATE pages SET extraction_status = ? WHERE page_uid = ?",
                (PAGE_PROCESSING, page_uid),
            )

    # -- run files ---------------------------------------------------------
    def add_run_file(
        self,
        run_id: str,
        rel_path: str,
        sha256: str | None,
        size_bytes: int | None,
        mtime: float | None,
        page_count: int | None,
        status: str,
        first_error: str | None = None,
    ) -> int:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT INTO run_files (run_id, rel_path, sha256, size_bytes, mtime,
                    page_count, status, discovered_at, first_error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, rel_path, sha256, size_bytes, mtime, page_count,
                    status, utcnow(), first_error,
                ),
            )
            return int(cur.lastrowid)

    def get_run_files(self, run_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_files WHERE run_id = ? ORDER BY rel_path", (run_id,)
            ).fetchall()
        )

    def get_run_file_by_path(self, run_id: str, rel_path: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM run_files WHERE run_id = ? AND rel_path = ?",
            (run_id, rel_path),
        ).fetchone()

    def update_run_file_status(
        self, run_file_id: int, status: str, first_error: str | None = None
    ) -> None:
        with self.transaction() as cur:
            if first_error is not None:
                cur.execute(
                    "UPDATE run_files SET status = ?, first_error = ? WHERE run_file_id = ?",
                    (status, first_error, run_file_id),
                )
            else:
                cur.execute(
                    "UPDATE run_files SET status = ? WHERE run_file_id = ?",
                    (status, run_file_id),
                )

    def manifest(self, run_id: str) -> dict[str, str | None]:
        return {
            r["rel_path"]: r["sha256"] for r in self.get_run_files(run_id)
        }

    # -- input occurrences (Offline Core 2) --------------------------------
    #
    # These rows are the durable occurrence-level accountability record. They
    # never replace `run_files`/`run_pages`; identical content at two paths keeps
    # two occurrence rows that map onto the same shared page evidence.
    _RUN_INPUT_FIELDS = frozenset({
        "status",
        "disposition",
        "reason",
        "content_duplicate_of_input_id",
        "run_file_id",
        "page_count",
        "pages_discovered",
        "pages_registered",
        "pages_processed",
        "pages_failed",
        "sha256",
        "size_bytes",
        "mtime",
    })

    def add_run_input(
        self,
        *,
        input_id: str,
        run_id: str,
        ordinal: int,
        rel_path: str,
        abs_path: str,
        kind: str,
        status: str,
        disposition: str,
        reason: str | None = None,
        content_duplicate_of_input_id: str | None = None,
        run_file_id: int | None = None,
        page_count: int = 0,
        pages_discovered: int = 0,
        pages_registered: int = 0,
        pages_processed: int = 0,
        pages_failed: int = 0,
        sha256: str | None = None,
        size_bytes: int | None = None,
        mtime: float | None = None,
    ) -> str:
        now = utcnow()
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT INTO run_inputs (
                    input_id, run_id, ordinal, rel_path, abs_path, kind,
                    size_bytes, mtime, sha256, status, disposition, reason,
                    content_duplicate_of_input_id, run_file_id, page_count,
                    pages_discovered, pages_registered, pages_processed,
                    pages_failed, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    input_id, run_id, ordinal, rel_path, abs_path, kind,
                    size_bytes, mtime, sha256, status, disposition, reason,
                    content_duplicate_of_input_id, run_file_id, page_count,
                    pages_discovered, pages_registered, pages_processed,
                    pages_failed, now, now,
                ),
            )
        return input_id

    def get_run_inputs(self, run_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_inputs WHERE run_id = ? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
        )

    def get_run_input(self, input_id: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM run_inputs WHERE input_id = ?", (input_id,)
        ).fetchone()

    def get_run_input_by_path(self, run_id: str, rel_path: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM run_inputs WHERE run_id = ? AND rel_path = ? "
            "ORDER BY ordinal LIMIT 1",
            (run_id, rel_path),
        ).fetchone()

    def run_inputs_exist(self, run_id: str) -> bool:
        try:
            row = self.conn.execute(
                "SELECT 1 FROM run_inputs WHERE run_id = ? LIMIT 1", (run_id,)
            ).fetchone()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                return False
            raise
        return row is not None

    def update_run_input(self, input_id: str, **fields: Any) -> None:
        unknown = set(fields) - self._RUN_INPUT_FIELDS
        if unknown:
            raise ValueError(f"unsupported run_input fields: {sorted(unknown)}")
        if not fields:
            return
        assignments = ", ".join(f"{key} = ?" for key in fields)
        params = list(fields.values()) + [utcnow(), input_id]
        with self.transaction() as cur:
            cur.execute(
                f"UPDATE run_inputs SET {assignments}, updated_at = ? WHERE input_id = ?",
                tuple(params),
            )

    def add_run_input_page(
        self,
        *,
        input_id: str,
        run_id: str,
        run_page_id: int | None,
        page_uid: str,
        page_index: int,
        disposition: str,
        reused: bool = False,
        reason: str | None = None,
    ) -> None:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT INTO run_input_pages (
                    input_id, run_id, run_page_id, page_uid, page_index,
                    disposition, reused, reason, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(input_id, page_index) DO UPDATE SET
                    run_page_id = excluded.run_page_id,
                    page_uid = excluded.page_uid,
                    disposition = excluded.disposition,
                    reused = excluded.reused,
                    reason = excluded.reason,
                    updated_at = excluded.updated_at
                """,
                (
                    input_id, run_id, run_page_id, page_uid, page_index,
                    disposition, int(reused), reason, utcnow(),
                ),
            )

    def get_run_input_pages(self, input_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_input_pages WHERE input_id = ? "
                "ORDER BY page_index",
                (input_id,),
            ).fetchall()
        )

    def get_run_input_pages_for_run(self, run_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_input_pages WHERE run_id = ? "
                "ORDER BY input_id, page_index",
                (run_id,),
            ).fetchall()
        )

    def update_run_input_page(
        self,
        *,
        input_id: str,
        page_index: int,
        disposition: str,
        reason: str | None = None,
        reused: bool | None = None,
    ) -> None:
        with self.transaction() as cur:
            if reused is None:
                cur.execute(
                    "UPDATE run_input_pages SET disposition = ?, reason = ?, "
                    "updated_at = ? WHERE input_id = ? AND page_index = ?",
                    (disposition, reason, utcnow(), input_id, page_index),
                )
            else:
                cur.execute(
                    "UPDATE run_input_pages SET disposition = ?, reason = ?, "
                    "reused = ?, updated_at = ? WHERE input_id = ? AND page_index = ?",
                    (disposition, reason, int(reused), utcnow(), input_id, page_index),
                )

    # -- run pages ---------------------------------------------------------
    def add_run_page(
        self,
        run_id: str,
        run_file_id: int,
        page_uid: str,
        page_index: int,
        status: str,
        reused: bool = False,
    ) -> int:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO run_pages
                    (run_id, run_file_id, page_uid, page_index, status, reused)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, run_file_id, page_uid, page_index, status, int(reused)),
            )
            if cur.rowcount == 0:
                row = self.conn.execute(
                    "SELECT run_page_id FROM run_pages WHERE run_id = ? AND page_uid = ?",
                    (run_id, page_uid),
                ).fetchone()
                return int(row["run_page_id"])
            return int(cur.lastrowid)

    def get_run_page_by_uid(self, run_id: str, page_uid: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM run_pages WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        ).fetchone()

    def get_run_pages(
        self, run_id: str, statuses: Iterable[str] | None = None
    ) -> list[sqlite3.Row]:
        if statuses:
            placeholders = ",".join("?" for _ in statuses)
            return list(
                self.conn.execute(
                    f"SELECT * FROM run_pages WHERE run_id = ? AND status IN ({placeholders}) "
                    "ORDER BY run_file_id, page_index",
                    (run_id, *statuses),
                ).fetchall()
            )
        return list(
            self.conn.execute(
                "SELECT * FROM run_pages WHERE run_id = ? ORDER BY run_file_id, page_index",
                (run_id,),
            ).fetchall()
        )

    def get_run_page(self, run_page_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM run_pages WHERE run_page_id = ?", (run_page_id,)
        ).fetchone()

    def get_run_pages_for_file(self, run_file_id: int) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM run_pages WHERE run_file_id = ? ORDER BY page_index",
                (run_file_id,),
            ).fetchall()
        )

    def count_reused_run_pages(self, run_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM run_pages WHERE run_id = ? AND reused = 1",
            (run_id,),
        ).fetchone()
        return int(row["n"]) if row else 0

    def reset_processing_run_pages(self, run_id: str) -> int:
        """Recover pages left mid-flight by an interrupted process."""
        with self.transaction() as cur:
            cur.execute(
                "UPDATE run_pages SET status = ?, claimed_at = NULL "
                "WHERE run_id = ? AND status = ?",
                (PAGE_PENDING, run_id, PAGE_PROCESSING),
            )
            reverted = cur.rowcount
            cur.execute(
                "UPDATE pages SET extraction_status = ? WHERE page_uid IN "
                "(SELECT page_uid FROM run_pages WHERE run_id = ? AND status = ?)",
                (PAGE_PENDING, run_id, PAGE_PENDING),
            )
            return reverted

    def claim_run_page(self, run_page_id: int) -> None:
        with self.transaction() as cur:
            cur.execute(
                "UPDATE run_pages SET status = ?, claimed_at = ?, attempts = attempts + 1 "
                "WHERE run_page_id = ?",
                (PAGE_PROCESSING, utcnow(), run_page_id),
            )

    def complete_run_page(self, run_page_id: int, status: str, reused: bool | None = None) -> None:
        with self.transaction() as cur:
            if reused is None:
                cur.execute(
                    "UPDATE run_pages SET status = ?, completed_at = ? WHERE run_page_id = ?",
                    (status, utcnow(), run_page_id),
                )
            else:
                cur.execute(
                    "UPDATE run_pages SET status = ?, completed_at = ?, reused = ? "
                    "WHERE run_page_id = ?",
                    (status, utcnow(), int(reused), run_page_id),
                )

    def mark_run_page_failed(self, run_page_id: int) -> None:
        with self.transaction() as cur:
            cur.execute(
                "UPDATE run_pages SET status = ?, completed_at = ?, error_count = error_count + 1 "
                "WHERE run_page_id = ?",
                (PAGE_FAILED, utcnow(), run_page_id),
            )

    # -- errors ------------------------------------------------------------
    def add_error(
        self,
        run_id: str,
        stage: str,
        error_type: str,
        message: str,
        run_file_id: int | None = None,
        page_uid: str | None = None,
        page_index: int | None = None,
        traceback_text: str | None = None,
    ) -> int:
        with self.transaction() as cur:
            cur.execute(
                """
                INSERT INTO processing_errors (run_id, run_file_id, page_uid, page_index,
                    stage, error_type, message, traceback, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, run_file_id, page_uid, page_index, stage, error_type,
                    message, traceback_text, utcnow(),
                ),
            )
            return int(cur.lastrowid)

    def get_errors(self, run_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM processing_errors WHERE run_id = ? ORDER BY error_id",
                (run_id,),
            ).fetchall()
        )

    # -- coverage / reporting ---------------------------------------------
    def count_run_pages_by_status(self, run_id: str) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT status, COUNT(*) AS n FROM run_pages WHERE run_id = ? GROUP BY status",
            (run_id,),
        ).fetchall()
        return {r["status"]: r["n"] for r in rows}

    def count_run_files_by_status(self, run_id: str) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT status, COUNT(*) AS n FROM run_files WHERE run_id = ? GROUP BY status",
            (run_id,),
        ).fetchall()
        return {r["status"]: r["n"] for r in rows}

    def count_run_spans(self, run_id: str) -> int:
        row = self.conn.execute(
            """
            SELECT COUNT(*) AS n FROM text_spans s
            JOIN run_pages rp ON rp.page_uid = s.page_uid
            WHERE rp.run_id = ?
            """,
            (run_id,),
        ).fetchone()
        return int(row["n"]) if row else 0

    def total_pages_for_run(self, run_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM run_pages WHERE run_id = ?", (run_id,)
        ).fetchone()
        return int(row["n"]) if row else 0

    def get_spans(self, page_uid: str, limit: int | None = None) -> list[sqlite3.Row]:
        sql = (
            "SELECT * FROM text_spans WHERE page_uid = ? "
            "ORDER BY block_no, line_no, span_no"
        )
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        return list(self.conn.execute(sql, (page_uid,)).fetchall())

    def run_page_ids_for_status(self, run_id: str, status: str) -> list[int]:
        return [
            int(r["run_page_id"])
            for r in self.conn.execute(
                "SELECT run_page_id FROM run_pages WHERE run_id = ? AND status = ? "
                "ORDER BY run_file_id, page_index",
                (run_id, status),
            ).fetchall()
        ]


def _json_dumps(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
