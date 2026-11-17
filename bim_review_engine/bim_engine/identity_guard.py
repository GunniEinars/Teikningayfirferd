"""File-level sheet-number guard for the persisted drawing identity (EV-9F).

The unchanged identity extractor reads each page on its own. On unfamiliar
title blocks it sometimes takes a per-file constant (a job number printed on
every page) or the page's own project number as the sheet number. Such a value
then feeds false duplicate-sheet and convention findings and resolves drawing
references to the wrong page.

This module applies the frozen, sealed-tested number guard of
:mod:`bim_engine.titleblock_shadow` (``read_document(..., mode="guard")``,
default :class:`~bim_engine.titleblock_shadow.GuardOptions`) unchanged, and
exposes **only its number decision**: for each page, whether the persisted
sheet number is rejected and why. Nothing else of the reader is used: its
project, title and revision readings are never persisted or shown (project
recovery failed its sealed test, see ``docs/EV-9C-H_SEALED_PROTOCOL.md``).

The decision is *evidence*, not a rewrite: ``annotate`` stores it under
``evidence_json["identity_guard"]`` and the printed identifier columns stay
exactly as the extractor wrote them. Consumers that must not treat a rejected
value as a sheet number read identities through :func:`effective_identity`.

Scope (exactly what was tested, nothing wider):

* the *constant* rule is per source file (pages sharing one ``pages.sha256``):
  a delivery of one PDF per sheet has no file-level repeat and is not guarded
  by it; the *project-number* rule is per page and applies to any page;
* only a number the extractor took from the **native title block** can be
  rejected. A filename-derived number and an OCR-supported or fused title-block
  number are never rejected (neither occurred in the measured data, and an OCR
  page has no native labelled cell that could confirm a genuine repeat);
* EV-15B-8F adds the second OCR rule: an OCR-sourced number whose block failed the title-block
  test at index time (fewer than three distinct non-revision field labels near the
  drawing-number label) is rejected (`REASON_OCR_BLOCK_GATE`);
* EV-15B-8D (1.1.0) adds one page-local rule for OCR title-block numbers
  (title-block and body-tile scope): a number equal to the same page's own OCR-read
  ``project_number`` field is rejected. It reads no other page, so it cannot hide a
  real duplicate-number finding, and it never applies to a native number;
* a set-wide printed number is rejected like any other per-file constant unless
  the page's own labelled number cell confirms it.
"""

from __future__ import annotations

import sqlite3

import hashlib
import json
from typing import Any, Iterable, Mapping

from .extraction import page_frame_size
from .textgroups import spans_from_rows
from .titleblock_shadow import (
    TITLEBLOCK_SHADOW_VERSION,
    GuardOptions,
    PageInput,
    read_document,
)

#: Version of the production guard contract (evidence key, effective view).
IDENTITY_GUARD_VERSION = "1.2.0"

EVIDENCE_KEY = "identity_guard"

#: Stable reason codes persisted in the evidence.
REASON_FILE_CONSTANT = "per_file_constant"
REASON_PROJECT_ROLE = "project_number"
#: EV-15B-8D: an OCR-read sheet number that equals the page's own OCR-read project number field.
REASON_OCR_PROJECT_FIELD = "ocr_project_number_field"
#: EV-15B-8F: an OCR-sourced sheet number whose block did not pass the title-block test (too few field labels).
REASON_OCR_BLOCK_GATE = "ocr_block_gate"

_TRACE_REASONS = {
    "guard_constant_rejected": REASON_FILE_CONSTANT,
    "guard_project_role_rejected": REASON_PROJECT_ROLE,
}

#: Identifier columns blanked in the effective view of a rejected identity, and
#: the values an identity without any sheet number carries natively.
_BLANKED = {
    "full_identifier": None,
    "normalized_identifier": None,
    "titleblock_identifier": None,
    "identifier_source": "none",
    "agreement": "none",
}


def _single(values: Iterable[Any]) -> str:
    """One distinct non-empty value, verbatim, or ``""`` when ambiguous."""
    distinct = {str(value or "") for value in values}
    distinct.discard("")
    return distinct.pop() if len(distinct) == 1 else ""


def compute_rejections(conn, run_id: str) -> dict[str, str]:
    """``page_uid -> reason`` for every persisted sheet number the guard rejects.

    Pure read. Only pages that carry a persisted sheet number are analysed: the
    guard's number decision depends on the numbers of the same file, the page's
    own project value and the page's own labelled number cell, never on a page
    without a number.
    """
    numbers: dict[str, list[str]] = {}
    eligible: dict[str, bool] = {}
    ocr_numbered: dict[str, bool] = {}
    gate_failed: set[str] = set()
    for row in conn.execute(
        "SELECT page_uid, full_identifier, identifier_source, evidence_json "
        "FROM drawing_identities WHERE run_id = ? ORDER BY page_uid, identity_id",
        (run_id,),
    ):
        uid = str(row["page_uid"])
        numbers.setdefault(uid, []).append(row["full_identifier"])
        eligible[uid] = eligible.get(uid, True) and _native_titleblock_number(row)
        ocr_numbered[uid] = ocr_numbered.get(uid, True) and _ocr_titleblock_number(row)
        if _ocr_gate_failed(row):
            gate_failed.add(uid)
    engine_number = {uid: _single(values) for uid, values in numbers.items()}
    numbered = sorted(uid for uid, value in engine_number.items() if value)
    if not numbered:
        return {}

    projects: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT page_uid, field_value FROM titleblock_fields "
        "WHERE run_id = ? AND field_key = 'project_number' ORDER BY field_id",
        (run_id,),
    ):
        projects.setdefault(str(row["page_uid"]), []).append(row["field_value"])

    pages: list[PageInput] = []
    for uid in numbered:
        page = conn.execute(
            "SELECT sha256, rotation, width_pt, height_pt, crop_x0, crop_y0, "
            "crop_x1, crop_y1, rect_x0, rect_y0, rect_x1, rect_y1 "
            "FROM pages WHERE page_uid = ?",
            (uid,),
        ).fetchone()
        if page is None:
            continue
        width, height = page_frame_size(page)
        if not (width and height):
            continue
        spans = conn.execute(
            "SELECT block_no, line_no, span_no, text, x0, y0, x1, y1, font, size, "
            "direction_x, direction_y FROM text_spans WHERE page_uid = ? "
            "ORDER BY block_no, line_no, span_no",
            (uid,),
        ).fetchall()
        pages.append(
            PageInput(
                page_uid=uid,
                file_key=str(page["sha256"] or f"page:{uid}"),
                width=float(width),
                height=float(height),
                rotation=int(page["rotation"] or 0),
                spans=tuple(spans_from_rows(spans)),
                engine_values={
                    "number": engine_number[uid],
                    "project": _single(projects.get(uid, ())),
                },
            )
        )

    readings = read_document(pages, mode="guard", options=GuardOptions())
    rejected: dict[str, str] = {}
    # EV-15B-8D page-local OCR rule (the native shadow reader above cannot read an OCR page's
    # labelled cells and its sealed evidence covers native text only): an OCR-sourced sheet
    # number that equals the page's own OCR-read project number is a project identifier in the
    # sheet field. Silent is the safe outcome. It never fires on native numbers and does not
    # consult other pages, so it cannot hide a real duplicate-number finding.
    for uid in numbered:
        if not ocr_numbered.get(uid, False):
            continue
        if uid in gate_failed:
            rejected[uid] = REASON_OCR_BLOCK_GATE
            continue
        number = _norm_value(engine_number[uid])
        if number and any(_norm_value(value) == number for value in projects.get(uid, ())):
            rejected[uid] = REASON_OCR_PROJECT_FIELD
    for page in pages:
        reading = readings[page.page_uid]
        if reading.number:
            continue
        reason = _TRACE_REASONS.get(str(reading.trace.get("number") or ""))
        if reason is not None and eligible.get(page.page_uid, False):
            rejected[page.page_uid] = reason
    return rejected


def _norm_value(value: Any) -> str:
    return "".join(ch for ch in str(value or "").casefold() if ch.isalnum())


def _ocr_gate_failed(row: Any) -> bool:
    try:
        evidence = json.loads(row["evidence_json"] or "{}")
    except (TypeError, ValueError):
        return False
    gate = evidence.get("ocr_identity_gate") if isinstance(evidence, dict) else None
    return isinstance(gate, dict) and gate.get("passed") is False


def _ocr_titleblock_number(row: Any) -> bool:
    """True when the row's number came from OCR title-block evidence (title-block or body-tile scope)."""
    if not str(row["identifier_source"] or "").startswith("titleblock"):
        return False
    try:
        evidence = json.loads(row["evidence_json"] or "{}")
    except (TypeError, ValueError):
        return False
    if not isinstance(evidence, dict):
        return False
    return bool(evidence.get("ocr_only_titleblock_identity")) or str(
        evidence.get("titleblock_evidence_origin") or ""
    ) == "ocr"


def _native_titleblock_number(row: Any) -> bool:
    """True when the row's number came from the native title block."""
    if not str(row["identifier_source"] or "").startswith("titleblock"):
        return False
    try:
        evidence = json.loads(row["evidence_json"] or "{}")
    except (TypeError, ValueError):
        return False
    if not isinstance(evidence, dict):
        return False
    if evidence.get("ocr_only_titleblock_identity"):
        return False
    return str(evidence.get("titleblock_evidence_origin") or "native") == "native"


def input_digest(conn, run_id: str) -> str:
    """Digest of everything the annotation depends on for one run.

    A re-indexed page gets a new ``identity_id``, so the digest changes
    whenever any identity row was rewritten; an unchanged digest means the
    stored annotation is still exactly what a recomputation would write.
    """
    digest = hashlib.sha256()
    digest.update(f"{IDENTITY_GUARD_VERSION}|{TITLEBLOCK_SHADOW_VERSION}".encode())
    for row in conn.execute(
        "SELECT identity_id, page_uid, full_identifier, identifier_source, "
        "evidence_json FROM drawing_identities WHERE run_id = ? "
        "ORDER BY identity_id",
        (run_id,),
    ):
        # The current guard entry is part of the state: the digest stored right
        # after an annotation only matches while every entry is still in place.
        digest.update(
            f"\n{row['identity_id']}|{row['page_uid']}|{row['full_identifier']}|"
            f"{row['identifier_source']}|{guard_reason(row)}|"
            f"{_native_titleblock_number(row)}".encode("utf-8")
        )
    for row in conn.execute(
        "SELECT field_id, page_uid, field_value FROM titleblock_fields "
        "WHERE run_id = ? AND field_key = 'project_number' ORDER BY field_id",
        (run_id,),
    ):
        digest.update(
            f"\n{row['field_id']}|{row['page_uid']}|{row['field_value']}".encode("utf-8")
        )
    return digest.hexdigest()


def annotate(conn, run_id: str) -> int:
    """Recompute and persist the guard evidence for a whole indexed run.

    Recomputed from scratch from the unchanged identifier columns, so the
    result is independent of any earlier annotation and of the order pages
    were indexed in; a repeat run writes nothing. Returns the number of
    rejected pages.
    """
    rejected = compute_rejections(conn, run_id)
    updates: list[tuple[str, int]] = []
    for row in conn.execute(
        "SELECT identity_id, page_uid, full_identifier, evidence_json "
        "FROM drawing_identities WHERE run_id = ? ORDER BY identity_id",
        (run_id,),
    ).fetchall():
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except (TypeError, ValueError):
            evidence = {}
        if not isinstance(evidence, dict):
            evidence = {}
        reason = rejected.get(str(row["page_uid"]))
        wanted = (
            {
                "rejected": True,
                "reason": reason,
                "version": IDENTITY_GUARD_VERSION,
                "reader_version": TITLEBLOCK_SHADOW_VERSION,
                "authority": "set_level_evidence_identifier_columns_unchanged",
            }
            if reason and row["full_identifier"]
            else None
        )
        if evidence.get(EVIDENCE_KEY) == wanted:
            continue
        if wanted is None:
            evidence.pop(EVIDENCE_KEY, None)
        else:
            evidence[EVIDENCE_KEY] = wanted
        updates.append(
            (json.dumps(evidence, ensure_ascii=False, sort_keys=True), row["identity_id"])
        )
    if updates:
        with conn:
            conn.executemany(
                "UPDATE drawing_identities SET evidence_json = ? WHERE identity_id = ?",
                updates,
            )
    return len(rejected)


def guard_reason(row: Any) -> str | None:
    """The rejection reason recorded on an identity row, or ``None``."""
    try:
        raw = row["evidence_json"]
    except (KeyError, IndexError, TypeError):
        return None
    if not raw or EVIDENCE_KEY not in raw:
        return None
    try:
        evidence = json.loads(raw)
    except (TypeError, ValueError):
        return None
    entry = evidence.get(EVIDENCE_KEY) if isinstance(evidence, dict) else None
    if isinstance(entry, Mapping) and entry.get("rejected"):
        return str(entry.get("reason") or REASON_FILE_CONSTANT)
    return None


def effective_identity(row: Any) -> Any:
    """The identity as the cross-sheet logic must see it.

    An unrejected row is returned unchanged. A rejected row is returned as a
    plain mapping whose sheet-number columns are blank, exactly like an
    identity the extractor found no number for; every other column and the
    evidence (including the guard entry) is kept.
    """
    if guard_reason(row) is None:
        return row
    effective = {key: row[key] for key in row.keys()}
    for key, value in _BLANKED.items():
        if key in effective:
            effective[key] = value
    return effective


def effective_identities(rows: Iterable[Any]) -> list[Any]:
    """:func:`effective_identity` over a result set, order preserved."""
    return [effective_identity(row) for row in rows]


def effective_identity_rows(conn, run_id: str) -> list[Any]:
    """Every identity row of one run through the effective view (EV-15B-8J).

    The one shared loader for readers that need the guard's decision: it
    selects the whole row (so ``evidence_json`` is available to
    :func:`guard_reason`) and blanks the sheet-number columns of a rejected
    page exactly like :func:`effective_identity`. The stored rows are never
    changed.
    """
    # A cursor-level row factory: the caller's connection may be a plain tuple connection (EV-15B-8J:
    # the grid subject reader's), and the guard needs column access by name.
    cursor = conn.cursor()
    cursor.row_factory = sqlite3.Row
    rows = cursor.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? ORDER BY identity_id",
        (run_id,),
    ).fetchall()
    return effective_identities(rows)


def effective_identifier_by_page(conn, run_id: str) -> dict[str, str | None]:
    """``page_uid -> effective sheet number`` for one run (EV-15B-8J).

    A page whose number the guard rejects maps to ``None``, exactly like a page
    the extractor found no number for. The index keeps one identity row per
    page, so the mapping has one entry per page.
    """
    out: dict[str, str | None] = {}
    for row in effective_identity_rows(conn, run_id):
        out[str(row["page_uid"])] = row["full_identifier"]
    return out


__all__ = [
    "EVIDENCE_KEY",
    "IDENTITY_GUARD_VERSION",
    "REASON_FILE_CONSTANT",
    "REASON_PROJECT_ROLE",
    "annotate",
    "compute_rejections",
    "effective_identities",
    "effective_identity",
    "effective_identity_rows",
    "effective_identifier_by_page",
    "guard_reason",
    "input_digest",
]
