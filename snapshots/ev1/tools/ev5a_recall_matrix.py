"""EV-5A planted-error recall matrix across non-chain classes.

Measurement only. Copies disposable drawing-set source folders, plants one
single-span printed-token edit per site, runs the ordinary production pipeline
(scan -> extract -> index -> detect, native dimension comparison) on the
mutated copy and on an identity control (same pipeline, ``new_text ==
old_text``), and scores per class:

* ``caught_expected`` - a NEW signal of an expected rule/category citing the
  planted page;
* ``caught_other``    - a NEW signal of another rule/category citing it;
* ``missed``          - neither, with the first persisted stage that lost it.

Privacy: stdout and ``results_5a.json`` carry counts, family/class codes and
cause classes only. Page indices, spans, bounding boxes and printed text live
only in the private ledger under ``%TEMP%\\kilo\\ev5a\\`` and are never printed
or copied into the result. Read-only on every EV-0A database.

Usage:
    python snapshots/ev1/tools/ev5a_recall_matrix.py inventory --out %TEMP%\\kilo\\ev5a\\inventory.json
    python snapshots/ev1/tools/ev5a_recall_matrix.py run --out snapshots/ev1/results_5a.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_classifier as classifier  # noqa: E402
import ev1b_harness as harness  # noqa: E402
from bim_engine.duplicate_dimension import (  # noqa: E402
    OUTCOME_CONFLICTING,
    OUTCOME_CORROBORATED,
    detect_duplicate_dimensions,
)
from bim_engine.level_consistency import (  # noqa: E402
    detect_level_consistency,
    extract_level_sets,
)
from bim_engine.opening_schedule import detect_opening_schedule  # noqa: E402
from bim_engine.profiles import norm_identifier  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

DB_FILENAME = "bim_review.sqlite3"
INVENTORY_PATH = REPO_ROOT / "snapshots" / "ev0" / "inventory.json"
TEMP = Path(os.environ.get("TEMP") or (Path.home() / "AppData" / "Local" / "Temp"))
WORK_ROOT = TEMP / "kilo" / "ev5a"
LEDGER_PATH = WORK_ROOT / "ledger.json"
MISSED_LOCATOR_PATH = WORK_ROOT / "missed_locator.json"

CLASSES: dict[str, dict[str, Any]] = {
    "C1_duplicate_drawing_number": {
        "label": "duplicate drawing number",
        "expected": ("R-E1", "R-E2"),
    },
    "C2_foreign_project_number": {
        "label": "foreign project number",
        "expected": ("conflicting_project_identity", "R-J4"),
    },
    "C3_dead_cross_reference": {
        "label": "dead cross-reference",
        "expected": ("R-D1",),
    },
    "C4_level_contradiction": {
        "label": "level contradiction",
        "expected": ("R-J6",),
    },
    "C5_duplicate_extent_two_values": {
        "label": "duplicate extent with two values",
        "expected": ("R-I1",),
    },
    "C6_undefined_type_mark": {
        "label": "undefined opening type mark",
        "expected": ("R-J3",),
    },
    "C7_revision_letter": {
        "label": "revision letter",
        "expected": ("R-E1", "R-E2", "revision"),
    },
    "C8_scale_label": {
        "label": "printed scale label",
        "expected": (),
    },
}

#: Deliberate, value-free family preference: smallest eligible sets first and
#: at most two families per class (the phase caps at 6 per family / 24 per
#: class; fewer, spread plants keep the run bounded).
MAX_FAMILIES_PER_CLASS = 2
MAX_PLANTS_PER_FAMILY_CLASS = 6
MAX_PLANTS_PER_CLASS = 24
MIN_SITES_PER_FAMILY = 1
STEP_TIMEOUT = 1800

_SCALE_RE = re.compile(r"^\s*1\s*:\s*(\d{1,3})\s*$")
_LEVEL_FULL_RE = re.compile(r"^\s*GK\s*\+?\s*(-?\d{1,3})[.,](\d{2,3})\s*$", re.IGNORECASE)
_INTEGER_TEXT_RE = re.compile(r"^\d{2,7}$")
_DIGIT_RE = re.compile(r"\d")
_UNDEFINED_MARK_RE = re.compile(r"^([HG])(\d{1,2})$")
_MARK_SPAN_RE = re.compile(r"^\s*([HG])(\d{1,2})\s*$")

#: Keys that may never appear in the public results file.
_FORBIDDEN_KEYS = frozenset(
    {
        "rel_path",
        "old_text",
        "new_text",
        "bbox",
        "text",
        "page_uid",
        "page_uids",
        "anchor_text",
        "site_ref",
        "printed_text",
        "raw_identifier",
        "normalized_identifier",
        "identifier",
        "full_identifier",
        "titleblock_identifier",
        "field_value",
    }
)
#: Free-text fields that are static method/report prose, never drawing text.
_PROSE_KEYS = frozenset({"note", "method", "not_established"})
_FAMILY_CODE_RE = re.compile(r"^(case-[A-Za-z0-9-]+|set-[a-z0-9-]+|bench-[a-z0-9-]+)$")
_LONG_DIGITS_RE = re.compile(r"\d{6,}")


def privacy_violations(payload: Any, path: str = "$") -> list[str]:
    """Return JSON paths that would leak drawing text or identifiers.

    The scanner is structural: forbidden keys, path separators, long digit
    runs (drawing numbers) and long free text under non-prose keys. Family
    codes and the class/rule/cause vocabulary are allowed. Values are never
    echoed in the returned paths.
    """

    out: list[str] = []
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key)
            location = f"{path}.{key_text}"
            if key_text in _FORBIDDEN_KEYS:
                out.append(location)
                continue
            if key_text in _PROSE_KEYS:
                continue
            out.extend(privacy_violations(value, location))
        return out
    if isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            out.extend(privacy_violations(value, f"{path}[{index}]"))
        return out
    if isinstance(payload, str):
        text = payload.strip()
        if _FAMILY_CODE_RE.match(text):
            return out
        if "\\" in text or "/" in text:
            out.append(path)
            return out
        if _LONG_DIGITS_RE.search(text):
            out.append(path)
            return out
        if len(text) > 80:
            out.append(path)
        return out
    return out


@dataclass
class Site:
    """One planned single-span plant. ``old_text``/``new_text`` stay private."""

    class_name: str
    family: str
    page_uid: str
    page_index: int
    rel_path: str
    bbox: tuple[float, float, float, float]
    old_text: str
    new_text: str
    site_ref: dict[str, Any] = field(default_factory=dict)
    change_bucket: str = "unspecified"

    @property
    def mutation_id(self) -> str:
        return f"{self.class_name}:{self.page_uid}"

    def ledger_row(self) -> dict[str, Any]:
        return {
            "mutation_id": self.mutation_id,
            "class_name": self.class_name,
            "family": self.family,
            "page_index": self.page_index,
            "rel_path": self.rel_path,
            "bbox": list(self.bbox),
            "old_text": self.old_text,
            "new_text": self.new_text,
            "site_ref": self.site_ref,
            "change_bucket": self.change_bucket,
        }


# ---------------------------------------------------------------------------
# Generic database helpers
# ---------------------------------------------------------------------------


def latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def latest_detection(conn: sqlite3.Connection, run_id: str) -> str | None:
    row = conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row[0]) if row else None


def page_rows(db: Database, run_id: str) -> dict[str, dict[str, Any]]:
    rows = db.conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    return {str(row["page_uid"]): dict(row) for row in rows}


def _box(value: Any) -> tuple[float, float, float, float] | None:
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    if len(box) != 4 or box[2] <= box[0] or box[3] <= box[1]:
        return None
    return (box[0], box[1], box[2], box[3])


def _json(value: Any) -> Any:
    if value is None or isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _close_box(
    left: Sequence[float] | None,
    right: Sequence[float] | None,
    tolerance: float = 2.0,
) -> bool:
    if not left or not right:
        return False
    return all(abs(float(left[i]) - float(right[i])) <= tolerance for i in range(4))


class SpanCache:
    def __init__(self, db: Database):
        self.db = db
        self._cache: dict[str, list[dict[str, Any]]] = {}

    def spans(self, page_uid: str) -> list[dict[str, Any]]:
        if page_uid not in self._cache:
            self._cache[page_uid] = [
                dict(row) for row in self.db.get_spans(page_uid)
            ]
        return self._cache[page_uid]

    def matching(
        self,
        page_uid: str,
        text: str,
        box: Sequence[float] | None,
        tolerance: float = 2.0,
    ) -> dict[str, Any] | None:
        wanted = (text or "").strip()
        if not wanted:
            return None
        best: tuple[float, dict[str, Any]] | None = None
        for span in self.spans(page_uid):
            if str(span["text"] or "").strip() != wanted:
                continue
            span_box = (span["x0"], span["y0"], span["x1"], span["y1"])
            distance = (
                sum(abs(float(span_box[i]) - float(box[i])) for i in range(4))
                if box
                else 0.0
            )
            if box and not _close_box(span_box, box, tolerance):
                continue
            if best is None or distance < best[0]:
                best = (distance, span)
        return best[1] if best else None


# ---------------------------------------------------------------------------
# Value-free site inventory
# ---------------------------------------------------------------------------


def _titleblock_candidates(
    db: Database,
    run_id: str,
    spans: SpanCache,
    key: str,
) -> list[dict[str, Any]]:
    rows = db.conn.execute(
        "SELECT page_uid, field_value, x0, y0, x1, y1 FROM titleblock_fields "
        "WHERE run_id = ? AND field_key = ?",
        (run_id, key),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        page_uid = str(row["page_uid"])
        box = _box((row["x0"], row["y0"], row["x1"], row["y1"]))
        span = spans.matching(page_uid, row["field_value"], box)
        if span is None:
            continue
        text = str(span["text"] or "").strip()
        out.append(
            {
                "page_uid": page_uid,
                "text": text,
                "bbox": (span["x0"], span["y0"], span["x1"], span["y1"]),
            }
        )
    out.sort(key=lambda item: (item["page_uid"], item["bbox"]))
    return out


def _change_digit(text: str) -> str | None:
    """Change one digit, keeping the printed length (a plausibility edit)."""

    positions = [index for index, char in enumerate(text) if char.isdigit()]
    if not positions:
        return None
    index = positions[-1]
    original = int(text[index])
    replacement = str((original + 1) % 10)
    candidate = text[:index] + replacement + text[index + 1 :]
    if candidate == text:
        return None
    return candidate


def _change_letter(text: str) -> str | None:
    for index, char in enumerate(text):
        if char.isalpha():
            replacement = "B" if char.upper() != "B" else "C"
            if char.islower():
                replacement = replacement.lower()
            return text[:index] + replacement + text[index + 1 :]
    return None


def _identifiers(db: Database, run_id: str) -> dict[str, dict[str, Any]]:
    rows = db.conn.execute(
        "SELECT page_uid, identity_id, normalized_identifier, titleblock_identifier, "
        "identifier_source, agreement, revision_issue, drawing_title, scale, "
        "drawing_category, evidence_json FROM drawing_identities WHERE run_id = ? "
        "ORDER BY identity_id",
        (run_id,),
    ).fetchall()
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        out[str(row["page_uid"])] = dict(row)
    return out


def sites_c1(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    identities = _identifiers(db, run_id)
    candidates = _titleblock_candidates(db, run_id, spans, "drawing_number")
    usable: list[dict[str, Any]] = []
    for item in candidates:
        identity = identities.get(item["page_uid"])
        if identity is None:
            continue
        normalized = str(identity.get("normalized_identifier") or "")
        if not normalized or norm_identifier(item["text"]) != normalized:
            continue
        page = pages.get(item["page_uid"])
        if page is None:
            continue
        usable.append(
            {
                **item,
                "normalized": normalized,
                "page": page,
                "identity": identity,
                "scope": (_json(identity.get("evidence_json")) or {}).get(
                    "set_identity_scope"
                )
                or {},
            }
        )
    sites: list[Site] = []
    used_pages: set[str] = set()
    usable.sort(key=lambda item: (item["page_uid"], item["bbox"]))
    for left in usable:
        if left["page_uid"] in used_pages:
            continue
        if left["scope"].get("scope") == (
            "repeated_drawing_number_with_distinct_sheet_codes"
        ):
            continue
        for right in usable:
            if right["page_uid"] == left["page_uid"]:
                continue
            if right["page_uid"] in used_pages:
                continue
            if right["normalized"] == left["normalized"]:
                continue
            if right["page"]["rel_path"] == left["page"]["rel_path"]:
                continue
            if len(right["text"]) != len(left["text"]):
                continue
            new_normalized = norm_identifier(right["text"])
            if not new_normalized or new_normalized == left["normalized"]:
                continue
            sites.append(
                Site(
                    class_name="C1_duplicate_drawing_number",
                    family=family,
                    page_uid=left["page_uid"],
                    page_index=int(left["page"]["page_index"]),
                    rel_path=str(left["page"]["rel_path"]),
                    bbox=left["bbox"],
                    old_text=left["text"],
                    new_text=right["text"],
                    site_ref={
                        "identity_source": str(
                            left["identity"].get("identifier_source") or ""
                        ),
                        "same_length_pair": True,
                    },
                    change_bucket="same_length_identifier",
                )
            )
            used_pages.add(left["page_uid"])
            used_pages.add(right["page_uid"])
            break
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c2(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    candidates = _titleblock_candidates(db, run_id, spans, "project_number")
    sites: list[Site] = []
    used: set[str] = set()
    for item in candidates:
        if item["page_uid"] in used:
            continue
        page = pages.get(item["page_uid"])
        if page is None:
            continue
        text = item["text"]
        if len(text) < 3 or not _DIGIT_RE.search(text):
            continue
        new_text = _change_digit(text)
        if new_text is None or new_text == text:
            continue
        sites.append(
            Site(
                class_name="C2_foreign_project_number",
                family=family,
                page_uid=item["page_uid"],
                page_index=int(page["page_index"]),
                rel_path=str(page["rel_path"]),
                bbox=item["bbox"],
                old_text=text,
                new_text=new_text,
                site_ref={"field_key": "project_number"},
                change_bucket="one_digit",
            )
        )
        used.add(item["page_uid"])
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c3(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    identities = _identifiers(db, run_id)
    known = {str(row.get("normalized_identifier") or "") for row in identities.values()}
    rows = db.conn.execute(
        "SELECT page_uid, raw_identifier, normalized_identifier, reference_type, "
        "x0, y0, x1, y1 FROM \"references\" WHERE run_id = ? "
        "AND resolution_status IN ('resolved_unique', 'resolved_self') "
        "ORDER BY page_uid, x0, y0",
        (run_id,),
    ).fetchall()
    sites: list[Site] = []
    used: set[str] = set()
    for row in rows:
        page_uid = str(row["page_uid"])
        if page_uid in used:
            continue
        if str(row["reference_type"]) == "title_block_identity":
            continue
        page = pages.get(page_uid)
        if page is None:
            continue
        box = _box((row["x0"], row["y0"], row["x1"], row["y1"]))
        span = spans.matching(page_uid, str(row["raw_identifier"] or ""), box)
        if span is None:
            continue
        text = str(span["text"] or "").strip()
        if not _DIGIT_RE.search(text):
            continue
        new_text = _change_digit(text)
        if new_text is None:
            continue
        new_normalized = norm_identifier(new_text)
        if not new_normalized or new_normalized in known:
            continue
        sites.append(
            Site(
                class_name="C3_dead_cross_reference",
                family=family,
                page_uid=page_uid,
                page_index=int(page["page_index"]),
                rel_path=str(page["rel_path"]),
                bbox=(span["x0"], span["y0"], span["x1"], span["y1"]),
                old_text=text,
                new_text=new_text,
                site_ref={
                    "reference_type": str(row["reference_type"]),
                    "resolution_status": "resolved",
                },
                change_bucket="one_digit",
            )
        )
        used.add(page_uid)
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def _level_alternate(
    text: str,
    existing: set[float],
    value: float,
    partner_value: float | None = None,
) -> tuple[str, float] | None:
    match = _LEVEL_FULL_RE.match(text)
    if not match:
        return None
    whole, fraction = match.group(1), match.group(2)
    if len(fraction) == 2:
        units_per_mm = 0.1
        max_fraction = 99
    else:
        units_per_mm = 1.0
        max_fraction = 999
    base_fraction = int(fraction)
    whole_value = int(whole) * 1000
    for delta_mm in (10, -10, 20, -20, 30, -30, 40, -40, 50, -50,
                     60, -60, 70, -70, 80, -80, 90, -90):
        units = int(round(delta_mm * units_per_mm))
        new_fraction = base_fraction + units
        if new_fraction < 0 or new_fraction > max_fraction:
            continue
        new_value = (
            whole_value - new_fraction
            if whole_value < 0
            else whole_value + new_fraction
        )
        if abs(new_value - value) <= 5.0:
            continue
        if any(abs(new_value - item) <= 5.0 for item in existing):
            continue
        if partner_value is not None and abs(new_value - partner_value) <= 5.0:
            continue
        new_text = text.replace(
            f"{whole},{fraction}", f"{whole},{new_fraction:0{len(fraction)}d}", 1
        )
        if new_text != text:
            return new_text, float(new_value)
    return None


def _level_value(text: str) -> float | None:
    match = _LEVEL_FULL_RE.match(text)
    if not match:
        return None
    whole, fraction = match.group(1), match.group(2)
    value = int(whole) * 1000
    part = int(fraction) * (10 if len(fraction) == 2 else 1)
    return float(value - part) if value < 0 else float(value + part)


def _level_value_occurrences(
    page_spans: Sequence[Mapping[str, Any]], value: float
) -> int:
    """How many printed spans carry this level value on the page."""

    count = 0
    for span in page_spans:
        text = str(span["text"] or "").strip()
        parsed = _level_value(text)
        if parsed is not None and abs(parsed - value) < 0.5:
            count += 1
    return count


def sites_c4(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    result = extract_level_sets(db, run_id)
    members_by_key: dict[tuple[Any, ...], list[Any]] = defaultdict(list)
    series_counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for page_set in result.page_sets:
        members_by_key[
            (page_set.project_key, page_set.series_key, len(page_set.markers))
        ].append(page_set)
        series_counts[
            (str(page_set.series_key), str(page_set.project_key))
        ][len(page_set.markers)] += 1
    sites: list[Site] = []
    used: set[str] = set()
    ordered = sorted(result.page_sets, key=lambda item: item.page_uid)
    for page_set in ordered:
        key = (page_set.project_key, page_set.series_key, len(page_set.markers))
        members = members_by_key.get(key) or []
        if len(members) < 2:
            continue
        if page_set.page_uid in used:
            continue
        page = pages.get(page_set.page_uid)
        if page is None:
            continue
        # R-J6 refuses a project/series that mixes level counts (and a tied
        # modal count). Only the modal-count pages are comparable; keep the
        # gate explicit and target those pages.
        count_counter = series_counts[
            (str(page_set.series_key), str(page_set.project_key))
        ]
        modal_count, modal_n = sorted(
            count_counter.items(), key=lambda item: (-item[1], item[0])
        )[0]
        if len([n for n in count_counter.values() if n == modal_n]) > 1:
            continue
        if len(page_set.markers) != modal_count:
            continue
        uniform_series = len(count_counter) == 1
        # The phase premise: a same-series partner with the SAME level set.
        # R-J6 compares every page to its group's modal exact signature, so a
        # partner carrying that modal signature is the reference the mutation
        # will be tested against.
        signatures = Counter(item.values_mm for item in members)
        best_signature, best_count = sorted(
            signatures.items(), key=lambda item: (-item[1], item[0])
        )[0]
        modal_signatures = {
            signature for signature, count in signatures.items() if count == best_count
        }
        partner = next(
            (
                item
                for item in members
                if item.page_uid != page_set.page_uid
                and item.values_mm in modal_signatures
                and all(
                    abs(left.value_mm - right.value_mm) <= 5.0
                    for left, right in zip(page_set.markers, item.markers)
                )
            ),
            None,
        )
        if partner is None:
            continue
        existing = {marker.value_mm for marker in page_set.markers}
        page_spans = spans.spans(page_set.page_uid)
        # Never move the datum (lowest) level: R-J6 requires it to agree.
        for rank, marker in enumerate(page_set.markers):
            if rank == 0:
                continue
            # A duplicated printed value is deduplicated by R-J6. Editing one
            # copy would *increase* the level count and trip the count gate, so
            # only a uniquely printed level is a clean single-token target.
            if _level_value_occurrences(page_spans, marker.value_mm) != 1:
                continue
            span = spans.matching(page_set.page_uid, marker.text, marker.bbox)
            if span is None:
                continue
            text = str(span["text"] or "").strip()
            partner_value = partner.markers[rank].value_mm
            alternate = _level_alternate(text, existing, marker.value_mm, partner_value)
            if alternate is None:
                continue
            new_text, new_value = alternate
            lower = page_set.markers[rank - 1].value_mm
            upper = (
                page_set.markers[rank + 1].value_mm
                if rank + 1 < len(page_set.markers)
                else None
            )
            # Keep the rank order: crossing a neighbour turns one difference
            # into two and R-J6 refuses the alignment instead of comparing.
            if new_value <= lower or (upper is not None and new_value >= upper):
                continue
            sites.append(
                Site(
                    class_name="C4_level_contradiction",
                    family=family,
                    page_uid=page_set.page_uid,
                    page_index=int(page["page_index"]),
                    rel_path=str(page["rel_path"]),
                    bbox=(span["x0"], span["y0"], span["x1"], span["y1"]),
                    old_text=text,
                    new_text=new_text,
                    site_ref={
                        "rank": rank,
                        "level_count": len(page_set.markers),
                        "partner_pages": len(members) - 1,
                        "same_level_set_partner": True,
                        "uniform_series_count": uniform_series,
                    },
                    change_bucket="ten_mm_away_from_partner",
                )
            )
            used.add(page_set.page_uid)
            break
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c5(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    result = detect_duplicate_dimensions(db, run_id)
    sites: list[Site] = []
    for group in result.groups:
        if group.outcome != OUTCOME_CORROBORATED or len(group.readings) < 2:
            continue
        page = pages.get(group.page_uid)
        if page is None:
            continue
        chosen = None
        integer_values = [
            int(str(other.printed_text).strip())
            for other in group.readings
            if _INTEGER_TEXT_RE.match(str(other.printed_text or "").strip())
        ]
        for reading in group.readings:
            text = str(reading.printed_text or "").strip()
            if not _INTEGER_TEXT_RE.match(text):
                continue
            span = spans.matching(group.page_uid, text, reading.text_bbox)
            if span is None:
                continue
            value = int(text)
            basis = max(1, int(value * 0.005 + 0.5))
            deltas = []
            for multiple in (1, 2):
                for sign in (1, -1):
                    delta = sign * basis * multiple
                    if abs(delta) < max(0.6, 0.0012 * value):
                        continue
                    if abs(delta) > 0.015 * value:
                        continue
                    deltas.append(delta)
            for delta in deltas:
                candidate = value + delta
                candidate_text = str(candidate)
                if len(candidate_text) != len(text) or candidate <= 0:
                    continue
                if any(
                    abs(candidate - other) <= max(0.5, 0.001 * max(candidate, other))
                    for other in integer_values
                    if other != value
                ):
                    continue
                chosen = (reading, text, candidate_text, span, len(group.readings))
                break
            if chosen:
                break
        if chosen is None:
            continue
        reading, old_text, new_text, span, group_size = chosen
        sites.append(
            Site(
                class_name="C5_duplicate_extent_two_values",
                family=family,
                page_uid=group.page_uid,
                page_index=int(page["page_index"]),
                rel_path=str(page["rel_path"]),
                bbox=(span["x0"], span["y0"], span["x1"], span["y1"]),
                old_text=old_text,
                new_text=new_text,
                site_ref={
                    "group_size": group_size,
                    "scale_agreement": bool(reading.scale_agreement),
                },
                change_bucket="half_percent",
            )
        )
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c6(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    result = detect_opening_schedule(db, run_id)
    defined_by_family: dict[str, set[str]] = defaultdict(set)
    for schedule in result.schedule_pages:
        for mark in schedule.defined_marks:
            prefix = mark[:1]
            defined_by_family[prefix].add(mark)
    sites: list[Site] = []
    used: set[str] = set()
    for token in result.occurrences:
        if token.page_uid is None or token.page_uid in used:
            continue
        page = pages.get(token.page_uid)
        if page is None:
            continue
        span = spans.matching(
            token.page_uid, token.text, (token.x0, token.y0, token.x1, token.y1)
        )
        if span is None:
            continue
        text = str(span["text"] or "").strip()
        match = _MARK_SPAN_RE.match(text)
        if not match:
            continue
        prefix, number = match.group(1), match.group(2)
        defined = defined_by_family.get(prefix) or set()
        new_text = None
        for candidate_number in range(1, 100):
            candidate = f"{prefix}{candidate_number:0{len(number)}d}"
            if len(candidate) != len(text):
                continue
            if candidate in defined:
                continue
            if candidate == text:
                continue
            new_text = candidate
            break
        if new_text is None:
            continue
        sites.append(
            Site(
                class_name="C6_undefined_type_mark",
                family=family,
                page_uid=token.page_uid,
                page_index=int(page["page_index"]),
                rel_path=str(page["rel_path"]),
                bbox=(span["x0"], span["y0"], span["x1"], span["y1"]),
                old_text=text,
                new_text=new_text,
                site_ref={"defined_family_marks": len(defined)},
                change_bucket="undefined_mark",
            )
        )
        used.add(token.page_uid)
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c7(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    identities = _identifiers(db, run_id)
    by_norm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in identities.values():
        normalized = str(row.get("normalized_identifier") or "")
        if normalized:
            by_norm[normalized].append(row)
    duplicates = [
        rows for rows in by_norm.values() if len({row["page_uid"] for row in rows}) >= 2
    ]
    fields = db.conn.execute(
        "SELECT page_uid, field_key, field_value, x0, y0, x1, y1 "
        "FROM titleblock_fields WHERE run_id = ? "
        "AND field_key IN ('issue', 'revision', 'issue_number', 'revision_issue')",
        (run_id,),
    ).fetchall()
    candidates: list[dict[str, Any]] = []
    duplicate_pages = {
        str(row["page_uid"]) for rows in duplicates for row in rows
    }
    for row in fields:
        page_uid = str(row["page_uid"])
        if page_uid not in duplicate_pages:
            continue
        page = pages.get(page_uid)
        if page is None:
            continue
        box = _box((row["x0"], row["y0"], row["x1"], row["y1"]))
        span = spans.matching(page_uid, row["field_value"], box)
        if span is None:
            continue
        text = str(span["text"] or "").strip()
        new_text = _change_letter(text)
        if not text or new_text is None or new_text == text:
            continue
        candidates.append(
            {
                "page_uid": page_uid,
                "page": page,
                "text": text,
                "new_text": new_text,
                "bbox": (span["x0"], span["y0"], span["x1"], span["y1"]),
            }
        )
    sites: list[Site] = []
    used: set[str] = set()
    for item in sorted(candidates, key=lambda entry: (entry["page_uid"], entry["bbox"])):
        if item["page_uid"] in used:
            continue
        sites.append(
            Site(
                class_name="C7_revision_letter",
                family=family,
                page_uid=item["page_uid"],
                page_index=int(item["page"]["page_index"]),
                rel_path=str(item["page"]["rel_path"]),
                bbox=item["bbox"],
                old_text=item["text"],
                new_text=item["new_text"],
                site_ref={"duplicate_identifier_pages": len(duplicate_pages)},
                change_bucket="one_letter",
            )
        )
        used.add(item["page_uid"])
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


def sites_c8(
    db: Database, run_id: str, family: str, pages: Mapping[str, dict]
) -> list[Site]:
    spans = SpanCache(db)
    dims = db.conn.execute(
        "SELECT page_uid, view_key, COUNT(*) n FROM dimension_annotations "
        "WHERE run_id = ? AND status = 'supported' AND view_key IS NOT NULL "
        "GROUP BY page_uid, view_key",
        (run_id,),
    ).fetchall()
    enough = {
        (str(row["page_uid"]), str(row["view_key"])): int(row["n"])
        for row in dims
        if int(row["n"]) >= 3
    }
    views = db.conn.execute(
        "SELECT page_uid, view_key, scale_declarations_json FROM drawing_views "
        "WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    sites: list[Site] = []
    used: set[str] = set()
    ordered = sorted(views, key=lambda row: (str(row["page_uid"]), str(row["view_key"])))
    for row in ordered:
        page_uid = str(row["page_uid"])
        view_key = str(row["view_key"])
        if page_uid in used or (page_uid, view_key) not in enough:
            continue
        page = pages.get(page_uid)
        if page is None:
            continue
        declarations = _json(row["scale_declarations_json"]) or []
        for declaration in declarations if isinstance(declarations, list) else []:
            if str(declaration.get("kind")) == "title_block":
                continue
            text = str(declaration.get("text") or "").strip()
            match = _SCALE_RE.match(text)
            if not match:
                continue
            denominator = int(match.group(1))
            box = _box(declaration.get("bbox"))
            span = spans.matching(page_uid, text, box)
            if span is None:
                continue
            new_denominator = None
            for candidate in (
                denominator * 2,
                denominator // 2,
                denominator + 1,
                denominator + 5,
            ):
                if candidate <= 0 or candidate == denominator:
                    continue
                if not (5 <= candidate <= 500):
                    continue
                if len(str(candidate)) != len(str(denominator)):
                    continue
                new_denominator = candidate
                break
            if new_denominator is None:
                continue
            new_text = text.replace(str(denominator), str(new_denominator), 1)
            if len(new_text) != len(text) or new_text == text:
                continue
            sites.append(
                Site(
                    class_name="C8_scale_label",
                    family=family,
                    page_uid=page_uid,
                    page_index=int(page["page_index"]),
                    rel_path=str(page["rel_path"]),
                    bbox=(span["x0"], span["y0"], span["x1"], span["y1"]),
                    old_text=text,
                    new_text=new_text,
                    site_ref={"supported_readings": enough[(page_uid, view_key)]},
                    change_bucket="scale_ratio",
                )
            )
            used.add(page_uid)
            break
        if len(sites) >= MAX_PLANTS_PER_FAMILY_CLASS:
            break
    return sites


SITE_BUILDERS = {
    "C1_duplicate_drawing_number": sites_c1,
    "C2_foreign_project_number": sites_c2,
    "C3_dead_cross_reference": sites_c3,
    "C4_level_contradiction": sites_c4,
    "C5_duplicate_extent_two_values": sites_c5,
    "C6_undefined_type_mark": sites_c6,
    "C7_revision_letter": sites_c7,
    "C8_scale_label": sites_c8,
}


def native_entries() -> list[tuple[str, dict[str, Any]]]:
    payload = json.loads(INVENTORY_PATH.read_text(encoding="utf-8-sig"))
    entries: list[tuple[str, dict[str, Any]]] = []
    for entry in sorted(payload.get("families", []), key=lambda item: str(item.get("family"))):
        family = str(entry.get("family"))
        if not entry.get("indexed") or not entry.get("data_root"):
            continue
        if int((entry.get("pdf") or {}).get("native_pages") or 0) <= 0:
            continue
        root = Path(str(entry["data_root"]))
        if not (root / DB_FILENAME).exists():
            continue
        entries.append((family, dict(entry)))
    return entries


def inventory() -> dict[str, Any]:
    families: list[dict[str, Any]] = []
    totals: dict[str, Counter] = {name: Counter() for name in CLASSES}
    for family, entry in native_entries():
        db = Database.open_readonly(Path(str(entry["data_root"])) / DB_FILENAME)
        try:
            run_id = latest_run(db.conn)
            if run_id is None:
                families.append({"family": family, "available": False})
                continue
            pages = page_rows(db, run_id)
            counts: dict[str, int] = {}
            for class_name, builder in SITE_BUILDERS.items():
                try:
                    sites = builder(db, run_id, family, pages)
                except Exception as exc:  # pragma: no cover - defensive
                    counts[class_name] = 0
                    totals[class_name]["builder_error"] += 1
                    continue
                counts[class_name] = len(sites)
                totals[class_name][family] += len(sites)
                if sites:
                    totals[class_name]["families_with_sites"] += 1
            families.append(
                {
                    "family": family,
                    "available": True,
                    "pages": len(pages),
                    "sites": counts,
                }
            )
        finally:
            db.close()
    return {
        "phase": "EV-5A",
        "step": "eligible site inventory",
        "families": families,
        "totals": {name: dict(sorted(counter.items())) for name, counter in totals.items()},
    }


# ---------------------------------------------------------------------------
# Deterministic selection
# ---------------------------------------------------------------------------


def candidate_sites() -> tuple[dict[str, list[tuple[str, list[Site]]]], Counter]:
    """Return value-free class candidates, preferred family first.

    Ordering is ``(family page count, candidate count, family code)`` so the
    smallest eligible sets are attempted first. No printed value is used.
    """

    candidates: dict[str, list[tuple[str, list[Site]]]] = defaultdict(list)
    counts = Counter()
    entries = native_entries()
    entry_by_family = dict(entries)
    for family, entry in entries:
        db = Database.open_readonly(Path(str(entry["data_root"])) / DB_FILENAME)
        try:
            run_id = latest_run(db.conn)
            if run_id is None:
                continue
            pages = page_rows(db, run_id)
            for class_name, builder in SITE_BUILDERS.items():
                try:
                    sites = builder(db, run_id, family, pages)
                except Exception:
                    counts[f"{class_name}:builder_error"] += 1
                    continue
                counts[f"{class_name}:sites"] += len(sites)
                if sites:
                    counts[f"{class_name}:families_with_sites"] += 1
                    candidates[class_name].append((family, sites[:MAX_PLANTS_PER_FAMILY_CLASS]))
        finally:
            db.close()

    ordered: dict[str, list[tuple[str, list[Site]]]] = {}
    for class_name in CLASSES:
        families = [
            (family, sites)
            for family, sites in candidates.get(class_name, [])
            if len(sites) >= MIN_SITES_PER_FAMILY
        ]
        families.sort(
            key=lambda item: (
                0 if len(item[1]) >= 2 else 1,
                int(
                    (entry_by_family.get(item[0], {}).get("pdf") or {}).get("pages")
                    or 0
                ),
                len(item[1]),
                item[0],
            )
        )
        ordered[class_name] = families
        if not families:
            counts[f"{class_name}:no_eligible_site"] += 1
    return ordered, counts


def select_sites() -> dict[tuple[str, str], list[Site]]:
    """Compatibility wrapper: the first preferred family per class."""

    candidates, _counts = candidate_sites()
    selected: dict[tuple[str, str], list[Site]] = {}
    for class_name, families in candidates.items():
        if families:
            family, sites = families[0]
            selected[(family, class_name)] = sites
    return selected


# ---------------------------------------------------------------------------
# Signal loading and scoring
# ---------------------------------------------------------------------------


def _page_map(db: Database, run_id: str) -> dict[tuple[str, int], str]:
    rows = db.conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    return {
        (str(row["rel_path"]), int(row["page_index"])): str(row["page_uid"])
        for row in rows
    }


def _all_pages(db: Database, run_id: str) -> set[str]:
    rows = db.conn.execute(
        "SELECT page_uid FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchall()
    return {str(row["page_uid"]) for row in rows}


def _visual_findings(
    conn: sqlite3.Connection,
    run_id: str,
    page_uids: set[str],
    page_map: Mapping[tuple[str, int], str],
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT fingerprint, category, source_page_uid, target_page_uids_json, "
        "comparison_json, target_identifiers_json FROM visual_findings WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    uid_to_location = {
        uid: (rel_path, page_index) for (rel_path, page_index), uid in page_map.items()
    }
    out: list[dict[str, Any]] = []
    for row in rows:
        payloads = [
            _json(row["comparison_json"]),
            _json(row["target_identifiers_json"]),
        ]
        pages: set[str] = set()
        boxes: list[list[float]] = []
        points: list[tuple[float, float]] = []
        for payload in payloads:
            if payload is None:
                continue
            classifier._collect_pages(payload, page_uids, pages)
            classifier._collect_boxes(payload, boxes)
            classifier._collect_points(payload, points)
        source_page = str(row["source_page_uid"] or "")
        if source_page in page_uids:
            pages.add(source_page)
        targets = [
            str(target)
            for target in (_json(row["target_page_uids_json"]) or [])
            if isinstance(target, str) and target in page_uids
        ]
        for target in targets:
            pages.add(target)
        # Visual-finding fingerprints embed page_uid, which changes whenever a
        # page is re-saved; the persisted dominant/target representative can
        # also switch between runs. The identity control can only share the
        # category and the source page location.
        source_location = uid_to_location.get(source_page)
        stable_key = (str(row["category"] or ""), source_location)
        out.append(
            {
                "fingerprint": str(row["fingerprint"]),
                "stable_key": stable_key,
                "category": str(row["category"] or ""),
                "pages": pages,
                "boxes": boxes,
                "points": points,
            }
        )
    return out


def load_findings(
    db: Database, run_id: str, page_uids: set[str]
) -> list[dict[str, Any]]:
    """Findings plus their persisted ``finding_evidence`` pages and boxes.

    ``comparison_json`` alone often carries no page UID (R-D1/R-J6/R-J3 store
    the locatable evidence in ``finding_evidence``), so both are read.
    """

    detection = latest_detection(db.conn, run_id)
    if detection is None:
        rows = db.conn.execute(
            "SELECT finding_id, finding_fingerprint, rule_id, comparison_json, "
            "target_identifiers_json FROM findings WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    else:
        rows = db.conn.execute(
            "SELECT finding_id, finding_fingerprint, rule_id, comparison_json, "
            "target_identifiers_json FROM findings WHERE run_id = ? "
            "AND last_seen_detection_id = ?",
            (run_id, detection),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        pages: set[str] = set()
        boxes: list[list[float]] = []
        points: list[tuple[float, float]] = []
        for payload in (
            _json(row["comparison_json"]),
            _json(row["target_identifiers_json"]),
        ):
            if payload is None:
                continue
            classifier._collect_pages(payload, page_uids, pages)
            classifier._collect_boxes(payload, boxes)
            classifier._collect_points(payload, points)
        evidence = db.conn.execute(
            "SELECT page_uid, x0, y0, x1, y1 FROM finding_evidence "
            "WHERE finding_id = ?",
            (row["finding_id"],),
        ).fetchall()
        for item in evidence:
            page_uid = str(item["page_uid"] or "")
            if page_uid in page_uids:
                pages.add(page_uid)
            box = _box((item["x0"], item["y0"], item["x1"], item["y1"]))
            if box is not None:
                boxes.append(list(box))
        fingerprint = (
            str(row["finding_fingerprint"])
            if row["finding_fingerprint"]
            else f"{row['rule_id']}:{row['finding_id']}"
        )
        out.append(
            {
                "fingerprint": fingerprint,
                "rule_id": str(row["rule_id"] or ""),
                "pages": pages,
                "boxes": boxes,
                "points": points,
            }
        )
    return out


def load_signals(db: Database, run_id: str) -> dict[str, list[dict[str, Any]]]:
    pages = _all_pages(db, run_id)
    page_map = _page_map(db, run_id)
    findings = load_findings(db, run_id, pages)
    comparisons = classifier.current_comparisons(db.conn, run_id, pages)
    visual = _visual_findings(db.conn, run_id, pages, page_map)
    return {"findings": findings, "comparisons": comparisons, "visual": visual}


def new_signals(
    identity: Mapping[str, list[dict[str, Any]]],
    mutated: Mapping[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    identity_findings = {item["fingerprint"] for item in identity["findings"]}
    identity_visual = {item["stable_key"] for item in identity["visual"]}
    identity_comparisons = {item["key"]: item for item in identity["comparisons"]}
    out: list[dict[str, Any]] = []
    for item in mutated["findings"]:
        if item["fingerprint"] in identity_findings:
            continue
        out.append(
            {
                "kind": "finding",
                "label": item["rule_id"],
                "pages": item["pages"],
                "boxes": item["boxes"],
                "points": item["points"],
            }
        )
    for item in mutated["visual"]:
        if item["stable_key"] in identity_visual:
            continue
        out.append(
            {
                "kind": "visual_finding",
                "label": item["category"],
                "pages": item["pages"],
                "boxes": item["boxes"],
                "points": item["points"],
            }
        )
    for item in mutated["comparisons"]:
        previous = identity_comparisons.get(item["key"])
        is_new = previous is None
        changed = previous is not None and item["signal"] and not previous["signal"]
        if not (is_new or changed):
            continue
        if not item["signal"]:
            continue
        out.append(
            {
                "kind": "comparison",
                "label": "comparison_changed",
                "pages": item["pages"],
                "boxes": item["boxes"],
                "points": item["points"],
            }
        )
    return out


def _label_matches(label: str, expected: Sequence[str]) -> bool:
    if not expected:
        return False
    text = label.lower()
    for token in expected:
        token_text = token.lower()
        if token_text == "revision":
            if "revision" in text:
                return True
            continue
        if text == token_text or token_text in text:
            return True
    return False


def _signal_on_page(signal: Mapping[str, Any], page_uid: str) -> bool:
    return page_uid in set(signal.get("pages") or ())


def score_batch(
    sites: Sequence[Site],
    mutated_signals: Mapping[str, list[dict[str, Any]]],
    identity_signals: Mapping[str, list[dict[str, Any]]],
    mutated_page_map: Mapping[tuple[str, int], str],
    mutated_db: Database,
    mutated_run_id: str,
) -> tuple[list[dict[str, Any]], int]:
    signals = new_signals(identity_signals, mutated_signals)
    expected = CLASSES[sites[0].class_name]["expected"] if sites else ()
    records: list[dict[str, Any]] = []
    planted_pages: set[str] = set()
    for site in sites:
        page_uid = mutated_page_map.get((site.rel_path, site.page_index))
        if page_uid is None:
            records.append(
                {
                    "mutation_id": site.mutation_id,
                    "status": "missed",
                    "cause": "not_extracted",
                    "detail": "mutated_page_missing",
                    "caught_by": None,
                }
            )
            continue
        planted_pages.add(page_uid)
        on_page = [item for item in signals if _signal_on_page(item, page_uid)]
        expected_hits = [
            item for item in on_page if _label_matches(str(item["label"]), expected)
        ]
        if expected_hits:
            records.append(
                {
                    "mutation_id": site.mutation_id,
                    "status": "caught_expected",
                    "cause": None,
                    "caught_by": expected_hits[0]["label"],
                }
            )
        elif on_page:
            records.append(
                {
                    "mutation_id": site.mutation_id,
                    "status": "caught_other",
                    "cause": None,
                    "caught_by": on_page[0]["label"],
                }
            )
        else:
            cause = classify_miss(site, mutated_db, mutated_run_id, page_uid)
            records.append(
                {
                    "mutation_id": site.mutation_id,
                    "status": "missed",
                    "cause": cause,
                    "caught_by": None,
                }
            )
    side_effects = sum(
        1
        for signal in signals
        if not any(
            _signal_on_page(signal, page) for page in planted_pages
        )
    )
    return records, side_effects


# ---------------------------------------------------------------------------
# Miss-cause classification (persisted evidence only)
# ---------------------------------------------------------------------------


def _gate_code(reason: str) -> str:
    text = (reason or "").lower()
    if not text:
        return "unrecorded"
    for token, code in (
        ("scale", "scale"),
        ("revision", "revision"),
        ("series", "series"),
        ("count", "count"),
        ("project", "project"),
        ("termination", "termination"),
        ("span", "span"),
        ("alignment", "alignment"),
        ("architectural", "non_architectural"),
        ("schedule", "schedule"),
        ("family", "family"),
        ("view", "view"),
        ("mark", "mark"),
        ("subject", "subject"),
        ("footprint", "footprint"),
        ("ambiguous", "ambiguous"),
        ("refus", "refused"),
        ("exclusion", "excluded"),
    ):
        if token in text:
            return code
    return "other"


def _rule_evaluated(db: Database, run_id: str, rule_id: str) -> bool:
    detection = latest_detection(db.conn, run_id)
    if detection is None:
        return False
    row = db.conn.execute(
        "SELECT COUNT(*) n FROM rule_evaluations WHERE detection_id = ? AND rule_id = ?",
        (detection, rule_id),
    ).fetchone()
    return bool(row and int(row["n"]) > 0)


def _rule_reason(db: Database, run_id: str, rule_id: str) -> str | None:
    detection = latest_detection(db.conn, run_id)
    if detection is None:
        return None
    row = db.conn.execute(
        "SELECT reason FROM rule_evaluations WHERE detection_id = ? AND rule_id = ? "
        "AND outcome NOT IN ('clean', 'candidate') AND reason IS NOT NULL "
        "ORDER BY evaluation_id LIMIT 1",
        (detection, rule_id),
    ).fetchone()
    return str(row["reason"]) if row else None


def _page_field_value(
    db: Database, run_id: str, page_uid: str, key: str
) -> str | None:
    row = db.conn.execute(
        "SELECT field_value FROM titleblock_fields WHERE run_id = ? AND page_uid = ? "
        "AND field_key = ? ORDER BY field_id DESC LIMIT 1",
        (run_id, page_uid, key),
    ).fetchone()
    return str(row["field_value"]) if row else None


def _extraction_has(db: Database, page_uid: str, text: str, box: Sequence[float]) -> bool:
    """True when the changed token is present in the persisted page text.

    The production extractor may rebuild the span with slightly different
    bounds than PyMuPDF's guard measurement, so proximity is 12 pt, not the
    guard's 2 pt; the caller only distinguishes "not extracted at all" from a
    later stage.
    """

    cache = SpanCache(db)
    return cache.matching(page_uid, text, box, tolerance=12.0) is not None


def classify_miss(
    site: Site, db: Database, run_id: str, page_uid: str
) -> str:
    class_name = site.class_name
    if not _extraction_has(db, page_uid, site.new_text, site.bbox):
        return "not_extracted"

    if class_name in ("C1_duplicate_drawing_number", "C7_revision_letter"):
        key = {
            "C1_duplicate_drawing_number": "drawing_number",
            "C7_revision_letter": "issue",
        }[class_name]
        value = _page_field_value(db, run_id, page_uid, key)
        if class_name == "C7_revision_letter" and value is None:
            value = _page_field_value(db, run_id, page_uid, "revision")
        if value is None or value.strip() != site.new_text:
            return "not_indexed_as_class"
        identity = _identifiers(db, run_id).get(page_uid) or {}
        if class_name == "C7_revision_letter":
            revision = str(identity.get("revision_issue") or "")
            if revision and revision != site.new_text:
                return "not_indexed_as_class"
            duplicate = db.conn.execute(
                "SELECT evidence_json FROM drawing_identities WHERE run_id = ? "
                "AND page_uid != ? AND normalized_identifier = ("
                "SELECT normalized_identifier FROM drawing_identities WHERE run_id = ? "
                "AND page_uid = ? ORDER BY identity_id DESC LIMIT 1)",
                (run_id, page_uid, run_id, page_uid),
            ).fetchall()
            for row in duplicate:
                evidence = _json(row["evidence_json"]) or {}
                if (evidence.get("set_identity_scope") or {}).get("scope") == (
                    "repeated_drawing_number_with_distinct_sheet_codes"
                ):
                    return "rule_refused_by_gate:set_identity_scope"
        expected = CLASSES[class_name]["expected"]
        if not any(_rule_evaluated(db, run_id, token) for token in expected if token.startswith("R-")):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C2_foreign_project_number":
        value = _page_field_value(db, run_id, page_uid, "project_number")
        if value is None or value.strip() != site.new_text:
            return "not_indexed_as_class"
        from bim_engine.project_property_consistency import (
            build_project_pages,
            resolve_project_scopes,
        )

        project_pages, _unresolved = build_project_pages(db, run_id)
        page = next(
            (item for item in project_pages if item.page_uid == page_uid), None
        )
        if page is None:
            return "not_indexed_as_class"
        if page.project_ambiguous:
            return "rule_refused_by_gate:project_number_ambiguous"
        if not page.native_project_authority:
            return "rule_refused_by_gate:project_number_not_native"
        if page.project_unresolved or not page.project_key:
            return "rule_refused_by_gate:project_number_unresolved"
        _scopes, conflicts, refusal = resolve_project_scopes(project_pages)
        if not any(item.page.page_uid == page_uid for item in conflicts):
            if refusal.get("project_identity_unresolved"):
                return "rule_refused_by_gate:project_no_strict_majority"
            return "rule_ran_no_signal"
        if not _rule_evaluated(db, run_id, "R-J4"):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C3_dead_cross_reference":
        row = db.conn.execute(
            "SELECT raw_identifier, resolution_status FROM \"references\" "
            "WHERE run_id = ? AND page_uid = ? AND raw_identifier = ? "
            "ORDER BY reference_id DESC LIMIT 1",
            (run_id, page_uid, site.new_text),
        ).fetchone()
        if row is None:
            return "not_indexed_as_class"
        if str(row["resolution_status"]) in ("resolved_unique", "resolved_self"):
            return "rule_ran_no_signal"
        if str(row["resolution_status"]) == "ambiguous":
            return "rule_refused_by_gate:ambiguous"
        if not _rule_evaluated(db, run_id, "R-D1"):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C4_level_contradiction":
        levels = detect_level_consistency(db, run_id)
        refused = levels.refused_by_page.get(page_uid) or {}
        if refused:
            return "rule_refused_by_gate:" + sorted(refused)[0]
        comparisons = [
            item
            for item in levels.comparisons
            if page_uid in (item.source.page_uid, item.target.page_uid)
        ]
        if not comparisons:
            return "rule_refused_by_gate:no_level_partner"
        if not any(item.different for item in comparisons):
            return "rule_ran_no_signal:comparison_not_different"
        if not _rule_evaluated(db, run_id, "R-J6"):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C5_duplicate_extent_two_values":
        row = db.conn.execute(
            "SELECT status, scale_agreement, unit_status, printed_text "
            "FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND printed_text = ? ORDER BY annotation_key LIMIT 1",
            (run_id, page_uid, site.new_text),
        ).fetchone()
        if row is None:
            return "not_indexed_as_class"
        status = str(row["status"] or "")
        if status != "supported":
            return "rule_refused_by_gate:" + (status or "status")
        if not int(row["scale_agreement"] or 0):
            return "rule_refused_by_gate:scale_disagreement"
        duplicate = detect_duplicate_dimensions(db, run_id)
        matching = [
            group
            for group in duplicate.groups
            if group.page_uid == page_uid
            and any(
                reading.printed_text.strip() == site.new_text.strip()
                for reading in group.readings
            )
        ]
        if not matching:
            return "rule_ran_no_signal:reading_not_grouped"
        if not any(group.outcome == OUTCOME_CONFLICTING for group in matching):
            return "rule_ran_no_signal:value_within_group_tolerance"
        if not _rule_evaluated(db, run_id, "R-I1"):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C6_undefined_type_mark":
        result = detect_opening_schedule(db, run_id)
        if not result.schedule_pages:
            return "rule_refused_by_gate:no_schedule"
        seen = [token for token in result.occurrences if token.page_uid == page_uid]
        if not any(token.mark == site.new_text for token in seen):
            excluded = [
                item for item in result.excluded_pages if item.get("page_uid") == page_uid
            ]
            if excluded:
                return "rule_refused_by_gate:" + _gate_code(
                    str(excluded[0].get("reason") or "")
                )
            return "not_indexed_as_class"
        if not _rule_evaluated(db, run_id, "R-J3"):
            return "rule_not_selected_by_plan"
        return "rule_ran_no_signal"

    if class_name == "C8_scale_label":
        rows = db.conn.execute(
            "SELECT scale_declarations_json FROM drawing_views WHERE run_id = ? "
            "AND page_uid = ?",
            (run_id, page_uid),
        ).fetchall()
        for row in rows:
            for declaration in _json(row["scale_declarations_json"]) or []:
                if str(declaration.get("text") or "").strip() == site.new_text:
                    return "rule_ran_no_signal:no_scale_label_rule"
        return "not_indexed_as_class"

    return "unknown"


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


def run(
    out_path: Path,
    dry_run: bool = False,
    only_classes: set[str] | None = None,
    only_families: set[str] | None = None,
) -> dict[str, Any]:
    candidates, selection_counts = candidate_sites()
    only_classes = set(only_classes or ())
    only_families = set(only_families or ())
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    if LEDGER_PATH.exists():
        LEDGER_PATH.unlink()
    run_root = WORK_ROOT / "run"
    if run_root.exists():
        shutil.rmtree(run_root)
    ledger: list[dict[str, Any]] = []
    missed_records: list[dict[str, str]] = []
    totals: dict[str, Counter] = {name: Counter() for name in CLASSES}
    families_result: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"classes": {}, "batches": []}
    )
    entry_by_family = dict(native_entries())
    started = time.time()
    batch_index = 0

    for class_name in CLASSES:
        if only_classes and class_name not in only_classes:
            continue
        accepted = 0
        planted_this_class = 0
        for family, sites in candidates.get(class_name, []):
            if accepted >= MAX_FAMILIES_PER_CLASS:
                break
            if planted_this_class >= MAX_PLANTS_PER_CLASS:
                break
            if only_families and family not in only_families:
                continue
            if not sites:
                continue
            entry = entry_by_family.get(family)
            if entry is None:
                totals[class_name]["batch_error:family_missing"] += 1
                continue
            source_root = Path(str(entry["data_root"])).parent / "src"
            if not source_root.is_dir():
                totals[class_name]["batch_error:source_missing"] += 1
                continue
            if dry_run:
                totals[class_name]["would_plant"] += len(sites)
                continue
            batch_index += 1
            batch_root = WORK_ROOT / "run" / f"{batch_index:02d}_{class_name}_{family}"
            mutated_src = batch_root / "mutated_src"
            identity_src = batch_root / "identity_src"
            plans = [
                {
                    "mutation_id": site.mutation_id,
                    "rel_path": site.rel_path,
                    "page_index": site.page_index,
                    "bbox": list(site.bbox),
                    "old_text": site.old_text,
                    "new_text": site.new_text,
                    "class_name": site.class_name,
                    "family": site.family,
                }
                for site in sites
            ]
            records = harness._apply_mutations(
                source_root, mutated_src, plans, batch_root / "edit", identity=False
            )
            record_by_id = {record["mutation_id"]: record for record in records}
            planted_sites: list[Site] = []
            for site in sites:
                record = record_by_id.get(site.mutation_id) or {}
                clean = bool(record.get("planted") and not record.get("edit_unclean"))
                if not clean:
                    failure = str(record.get("failure") or "guard")
                    if record.get("edit_unclean"):
                        failure = "outside_region_diff"
                    totals[class_name]["mutation_failed"] += 1
                    totals[class_name][f"mutation_failed:{failure}"] += 1
                    totals[class_name][f"mutation_failed_family:{family}"] += 1
                    continue
                planted_sites.append(site)
            if not planted_sites:
                totals[class_name]["family_all_mutations_failed"] += 1
                continue
            planted_plans = [
                plan
                for plan in plans
                if plan["mutation_id"] in {site.mutation_id for site in planted_sites}
            ]
            harness._apply_mutations(
                source_root,
                identity_src,
                planted_plans,
                batch_root / "identity_edit",
                identity=True,
            )
            for site in planted_sites:
                ledger.append(site.ledger_row())
            mutated_run, mutated_error = harness.run_production(
                mutated_src, batch_root / "mutated_data", STEP_TIMEOUT
            )
            identity_run, identity_error = harness.run_production(
                identity_src, batch_root / "identity_data", STEP_TIMEOUT
            )
            family_result = families_result[family]
            family_result["batches"].append(
                {
                    "class": class_name,
                    "plants": len(planted_sites),
                    "mutated_error": mutated_error,
                    "identity_error": identity_error,
                }
            )
            if mutated_error or identity_error:
                totals[class_name]["batch_error"] += 1
                totals[class_name][
                    f"batch_error:{mutated_error or identity_error}"
                ] += 1
                continue
            mutated_db = Database.open_readonly(
                batch_root / "mutated_data" / DB_FILENAME
            )
            identity_db = Database.open_readonly(
                batch_root / "identity_data" / DB_FILENAME
            )
            try:
                mutated_run_id = latest_run(mutated_db.conn) or ""
                identity_run_id = latest_run(identity_db.conn) or ""
                mutated_page_map = _page_map(mutated_db, mutated_run_id)
                mutated_signals = load_signals(mutated_db, mutated_run_id)
                identity_signals = load_signals(identity_db, identity_run_id)
                scoring, side_effects = score_batch(
                    planted_sites,
                    mutated_signals,
                    identity_signals,
                    mutated_page_map,
                    mutated_db,
                    mutated_run_id,
                )
            finally:
                mutated_db.close()
                identity_db.close()
            accepted += 1
            planted_this_class += len(planted_sites)
            totals[class_name]["planted"] += len(planted_sites)
            totals[class_name]["batches"] += 1
            totals[class_name]["side_effect_findings"] += side_effects
            class_result = family_result["classes"].setdefault(
                class_name,
                {
                    "planted": 0,
                    "caught_expected": 0,
                    "caught_other": 0,
                    "missed": 0,
                    "causes": Counter(),
                    "caught_by": Counter(),
                },
            )
            for record in scoring:
                status = record["status"]
                class_result["planted"] += 1
                if status == "caught_expected":
                    class_result["caught_expected"] += 1
                    totals[class_name]["caught_expected"] += 1
                elif status == "caught_other":
                    class_result["caught_other"] += 1
                    totals[class_name]["caught_other"] += 1
                else:
                    class_result["missed"] += 1
                    totals[class_name]["missed"] += 1
                    cause = str(record.get("cause") or "unknown")
                    class_result["causes"][cause] += 1
                    totals[class_name][f"cause:{cause}"] += 1
                    missed_records.append(
                        {
                            "mutation_id": record["mutation_id"],
                            "cause": cause,
                        }
                    )
                if record.get("caught_by"):
                    label = str(record["caught_by"])
                    class_result["caught_by"][label] += 1
                    totals[class_name][f"caught_by:{label}"] += 1
            # The batch root is disposable; keep it only when it holds a miss so
            # the owner can inspect a missed plant. Counts still drive the result.
            if any(record["status"] == "missed" for record in scoring):
                family_result.setdefault("kept_batches", []).append(class_name)
            else:
                shutil.rmtree(batch_root, ignore_errors=True)

    elapsed = round(time.time() - started, 1)
    by_class: dict[str, dict[str, Any]] = {}
    for class_name, counter in totals.items():
        planted = int(counter.get("planted") or 0)
        caught = int(counter.get("caught_expected") or 0)
        caught_other = int(counter.get("caught_other") or 0)
        missed = int(counter.get("missed") or 0)
        by_class[class_name] = {
            "label": CLASSES[class_name]["label"],
            "expected_rules": list(CLASSES[class_name]["expected"]),
            "status": "measured" if planted else (
                "mutation_failed" if counter.get("mutation_failed")
                else "no_eligible_site"
                if (
                    counter.get("no_eligible_site")
                    or selection_counts.get(f"{class_name}:no_eligible_site")
                )
                else "not_run"
            ),
            "planted": planted,
            "caught_expected": caught,
            "caught_other": caught_other,
            "missed": missed,
            "recall": {
                "numerator": caught,
                "denominator": planted,
            },
            "mutation_failed": int(counter.get("mutation_failed") or 0),
            "mutation_failed_by_class": {
                key.split("mutation_failed:", 1)[1]: amount
                for key, amount in counter.items()
                if key.startswith("mutation_failed:")
            },
            "missed_causes": {
                key.split("cause:", 1)[1]: amount
                for key, amount in counter.items()
                if key.startswith("cause:")
            },
            "caught_by": {},
            "side_effect_findings": int(counter.get("side_effect_findings") or 0),
            "batches": int(counter.get("batches") or 0),
            "batch_errors": {
                key.split("batch_error:", 1)[1]: amount
                for key, amount in counter.items()
                if key.startswith("batch_error:")
            },
        }
        # Family-free caught_by label counts.
        labels: Counter = Counter()
        for key, amount in counter.items():
            if key.startswith("caught_by:"):
                labels[key.split("caught_by:", 1)[1]] += amount
        by_class[class_name]["caught_by"] = dict(sorted(labels.items()))

    families_out: list[dict[str, Any]] = []
    for family, payload in sorted(families_result.items()):
        classes: dict[str, Any] = {}
        for class_name, values in payload.get("classes", {}).items():
            classes[class_name] = {
                "planted": values["planted"],
                "caught_expected": values["caught_expected"],
                "caught_other": values["caught_other"],
                "missed": values["missed"],
                "missed_causes": dict(sorted(values["causes"].items())),
            }
        families_out.append(
            {
                "family": family,
                "classes": classes,
                "batches": payload.get("batches", []),
                "kept_batches": payload.get("kept_batches", []),
            }
        )

    result = {
        "phase": "EV-5A",
        "note": (
            "Counts, family/class codes and cause classes only. The private "
            "plant ledger (page, span, printed text) stays under %TEMP% and is "
            "not read into this file."
        ),
        "method": {
            "plants": "one single-span printed-token edit per site; a candidate is kept only when the realised-delta and outside-region-identical guards pass",
            "control": "same pipeline with new_text == old_text (identity control)",
            "caught": "a NEW finding/visual finding/comparison signal citing the planted page",
            "side_effect": "new signals not citing any planted page of the batch",
            "selection": "persisted rule-input rows only (value-free); fixed sorted order",
            "family_per_class_cap": MAX_FAMILIES_PER_CLASS,
            "plants_per_family_class_cap": MAX_PLANTS_PER_FAMILY_CLASS,
            "plants_per_class_cap": MAX_PLANTS_PER_CLASS,
        },
        "selection": dict(sorted(selection_counts.items())),
        "mutation_feasibility": {
            class_name: {
                "kept_plants": int(counter.get("planted") or 0),
                "guard_failed_candidates": int(counter.get("mutation_failed") or 0),
                "attempted_candidates": int(counter.get("planted") or 0)
                + int(counter.get("mutation_failed") or 0),
                "quarters_failed": bool(
                    (int(counter.get("mutation_failed") or 0) * 4)
                    > (
                        int(counter.get("planted") or 0)
                        + int(counter.get("mutation_failed") or 0)
                    )
                ),
            }
            for class_name, counter in totals.items()
        },
        "families": families_out,
        "by_class": by_class,
        "totals": {
            "planted": sum(item["planted"] for item in by_class.values()),
            "caught_expected": sum(item["caught_expected"] for item in by_class.values()),
            "caught_other": sum(item["caught_other"] for item in by_class.values()),
            "missed": sum(item["missed"] for item in by_class.values()),
            "mutation_failed": sum(item["mutation_failed"] for item in by_class.values()),
            "classes_measured": sum(
                1 for item in by_class.values() if item["status"] == "measured"
            ),
        },
        "elapsed_s": elapsed,
        "not_established": [
            "single non-blind sample; the 10 families are known",
            "no human adjudication of any finding or missed plant",
            "the planted population is not a statistical sample of real drafting errors",
            "one plant per page per batch; cross-class interactions are not measured",
            "C8 has no production rule that consumes the printed scale label (expected miss)",
            "C4 has no clean single-token target: every non-datum printed level in the only level family is duplicated on its sheet, so a one-token edit would change the level count",
        ],
    }
    violations = privacy_violations(result)
    if violations:
        # Fail closed: never write a public result that names drawing content.
        raise RuntimeError(
            "privacy scan failed at "
            + ", ".join(violations[:5])
            + (" ..." if len(violations) > 5 else "")
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=1, sort_keys=True), encoding="utf-8")
    if ledger:
        LEDGER_PATH.write_text(
            json.dumps(ledger, indent=1, ensure_ascii=False), encoding="utf-8"
        )
    missed = []
    cause_by_id = {row["mutation_id"]: row["cause"] for row in missed_records}
    for row in ledger:
        if row["mutation_id"] not in cause_by_id:
            continue
        missed.append(
            {
                "mutation_id": row["mutation_id"],
                "class_name": row["class_name"],
                "family": row["family"],
                "rel_path": row["rel_path"],
                "page_index": row["page_index"],
                "bbox": row["bbox"],
                "cause": cause_by_id[row["mutation_id"]],
            }
        )
    if missed:
        MISSED_LOCATOR_PATH.write_text(
            json.dumps(missed, indent=1, ensure_ascii=False), encoding="utf-8"
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("inventory")
    inv.add_argument("--out", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--out", required=True)
    run_parser.add_argument("--dry-run", action="store_true")
    run_parser.add_argument("--classes", default=None)
    run_parser.add_argument("--families", default=None)
    args = parser.parse_args(argv)
    if args.command == "inventory":
        payload = inventory()
        Path(args.out).write_text(
            json.dumps(payload, indent=1, sort_keys=True), encoding="utf-8"
        )
        print(json.dumps(payload["totals"], indent=1, sort_keys=True))
        return 0
    only_classes = (
        {item.strip() for item in args.classes.split(",") if item.strip()}
        if args.classes
        else None
    )
    only_families = (
        {item.strip() for item in args.families.split(",") if item.strip()}
        if args.families
        else None
    )
    result = run(
        Path(args.out),
        dry_run=bool(args.dry_run),
        only_classes=only_classes,
        only_families=only_families,
    )
    print(json.dumps(result["totals"], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
