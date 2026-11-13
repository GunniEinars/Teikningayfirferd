"""EV-9B — prepare a private, reviewer-labelled title-block truth sheet.

Read-only measurement. It samples 120 pages from 18 disposable indexing roots
(the 10 known native families and the 8 open blind families; the sealed blind
families and the held-out family are never opened), and writes a private TSV
whose native words come from the **persisted** ``text_spans`` of the latest
completed run, i.e. the exact CropBox-unrotated frame the engine stored.

The truth columns are left empty for the reviewer. Nothing here labels, judges
or describes a page, and nothing is imported by production code.

Privacy: stdout and ``results_9b.json`` carry counts and class names only. The
word text exists only in the private sheet under ``%TEMP%\\kilo\\ev9b\\``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine.profiles import (  # noqa: E402
    GENERIC_TITLEBLOCK_LABELS,
    TEKLA_IS,
    VERKIS_IS,
    norm_label,
)

PHASE = "EV-9B"
SEED = "ev9b-titleblock-truth-sheet-v1"
DB_FILENAME = "bim_review.sqlite3"
TEMP = Path(os.environ.get("TEMP") or (Path.home() / "AppData" / "Local" / "Temp"))
WORK_ROOT = TEMP / "kilo" / "ev9b"
DEFAULT_SHEET = WORK_ROOT / "truth_sheet.tsv"
DEFAULT_SELECTION = WORK_ROOT / "selection.json"
DEFAULT_OUT = REPO_ROOT / "snapshots" / "ev9" / "results_9b.json"

# The 10 known native families (every one has native pages in EV-0A inventory).
KNOWN_FAMILIES: tuple[tuple[str, str], ...] = (
    ("case-USK23020107", "known"),
    ("case-USK23050295", "known"),
    ("case-USK23070155", "known"),
    ("case-USK23100364", "known"),
    ("case-USK24020089", "known"),
    ("case-USK24030047", "known"),
    ("case-USK24100226", "known"),
    ("set-a", "known"),
    ("set-b", "known"),
    ("bench-wcu", "known"),
)
# The 8 open blind families from the EV-8A seal record.
OPEN_BLIND_FAMILIES: tuple[tuple[str, str], ...] = (
    ("i1-f01", "blind"),
    ("i1-f03", "blind"),
    ("i1-f07", "blind"),
    ("i1-f08", "blind"),
    ("i1-f10", "blind"),
    ("i1-f12", "blind"),
    ("i1-f13", "blind"),
    ("i1-f16", "blind"),
)
# EV-8A seal: never sampled, printed or counted beyond the published aggregate.
SEALED_BLIND_FAMILIES = frozenset({"i1-f02", "i1-f04", "i1-f05", "i1-f06"})
# Families whose pages the intake observed to be text documents (specification
# book, permit/description text, tender text). Used only to guarantee that the
# sheet contains at least 10 pages the reviewer can call "not a drawing"; it is
# an allocation class, not a label.
TEXT_DOCUMENT_FAMILIES = frozenset({"i1-f01", "i1-f16", "i1-f03"})
HELD_OUT_FAMILY = "case-USK23080234"

REGION_LOWER_RIGHT = (0.65, 0.65, 1.0, 1.0)  # lower-right 35 % x 35 %
REGION_RIGHT_STRIP = (0.75, 0.0, 1.0, 1.0)  # full-height right-hand 25 %
FAMILY_CAP = 12
STRATA = (
    ("no_titleblock_number", 40),
    ("has_titleblock_number", 40),
    ("shared_identifier", 20),
    ("revision_nonempty", 20),
)
TEXT_DOCUMENT_MIN = 10

_STRATUM_NAMES = tuple(name for name, _quota in STRATA)

# ``issue_number`` (Verkis revision column) and ``issue`` (generic revision
# label) are the same title-block field class for layout counting.
_LABEL_ALIASES = {"issue_number": "issue"}


def _canonical_label_key(key: str) -> str:
    return _LABEL_ALIASES.get(key, key)


def _build_label_lookup() -> dict[str, str]:
    """Fixed IS/EN label vocabulary, reusing the production lexicon."""
    lookup: dict[str, str] = {}
    for key, variants in GENERIC_TITLEBLOCK_LABELS.items():
        for variant in variants:
            normalized = norm_label(variant)
            if normalized:
                lookup.setdefault(normalized, _canonical_label_key(key))
    for profile in (TEKLA_IS, VERKIS_IS):
        for key, variants in profile.titleblock_labels.items():
            for variant in variants:
                normalized = norm_label(variant)
                if normalized:
                    lookup.setdefault(normalized, _canonical_label_key(key))
    return lookup


LABEL_LOOKUP: dict[str, str] = _build_label_lookup()


# ---------------------------------------------------------------------------
# Family registry (fail closed on sealed / held-out / unknown codes)
# ---------------------------------------------------------------------------


def resolve_family(code: str) -> tuple[str, str, Path]:
    """Return ``(code, cohort, data_root)`` or raise.

    Sealed blind families, the held-out family and any unknown code are
    rejected explicitly rather than skipped, so an accidental argument cannot
    open them.
    """
    if code == HELD_OUT_FAMILY:
        raise ValueError(f"{code} is the held-out family and must not be opened")
    if code in SEALED_BLIND_FAMILIES:
        raise ValueError(f"{code} is a sealed blind family and must not be sampled")
    for known_code, cohort in KNOWN_FAMILIES:
        if code == known_code:
            return code, cohort, TEMP / "kilo" / "ev0" / code / "data"
    for blind_code, cohort in OPEN_BLIND_FAMILIES:
        if code == blind_code:
            return code, cohort, TEMP / "kilo" / "ev8a" / "roots" / code / "data"
    raise ValueError(f"unknown or unauthorised family: {code}")


def build_registry(
    codes: Sequence[str] | None = None,
) -> list[tuple[str, str, Path]]:
    if codes is None:
        codes = [code for code, _ in KNOWN_FAMILIES] + [
            code for code, _ in OPEN_BLIND_FAMILIES
        ]
    registry = [resolve_family(code) for code in codes]
    codes_out = [entry[0] for entry in registry]
    if len(set(codes_out)) != len(codes_out):
        raise ValueError("duplicate family code")
    return registry


# ---------------------------------------------------------------------------
# Persisted rows
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PageRecord:
    family: str
    cohort: str
    page_uid: str
    file_index: int
    page_index: int
    page_w: float
    page_h: float
    rotation: int
    full_identifier: str | None
    titleblock_identifier: str | None
    normalized_identifier: str | None
    drawing_title: str | None
    revision: str | None
    project_number: str | None
    identifier_source: str | None

    @property
    def has_titleblock_number(self) -> bool:
        return bool((self.titleblock_identifier or "").strip())

    @property
    def no_titleblock_number(self) -> bool:
        return not self.has_titleblock_number

    @property
    def revision_nonempty(self) -> bool:
        return bool((self.revision or "").strip())

    @property
    def rank_key(self) -> str:
        return hashlib.sha256(
            f"{SEED}|{self.family}|{self.page_uid}".encode("utf-8")
        ).hexdigest()


@dataclass
class SpanRecord:
    page_uid: str
    block_no: int
    line_no: int
    span_no: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def order(self) -> tuple[int, int, int]:
        return (self.block_no, self.line_no, self.span_no)


@dataclass
class WordRecord:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    order: tuple[int, int, int, int]


@dataclass
class SelectedPage:
    record: PageRecord
    stratum: str
    spans: list[SpanRecord] = field(default_factory=list)


def _connect_ro(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"missing disposable database: {db_path.name}")
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, run_id DESC LIMIT 1"
    ).fetchone()
    if row is None:
        raise ValueError("no run in disposable database")
    return str(row["run_id"])


def _stored_frame(row: Mapping[str, Any]) -> tuple[float, float]:
    """CropBox-unrotated size, the frame of persisted text coordinates."""
    try:
        cx0 = float(row["crop_x0"])
        cy0 = float(row["crop_y0"])
        cx1 = float(row["crop_x1"])
        cy1 = float(row["crop_y1"])
    except (IndexError, KeyError, TypeError, ValueError):
        cx0 = cy0 = cx1 = cy1 = 0.0
    if cx1 > cx0 and cy1 > cy0:
        return (cx1 - cx0, cy1 - cy0)
    width = float(row["width_pt"] or 0.0)
    height = float(row["height_pt"] or 0.0)
    return (width, height)


def load_pages(
    conn: sqlite3.Connection, run_id: str, family: str, cohort: str
) -> list[PageRecord]:
    """Read one run's pages and the single persisted identity row per page."""
    files = {
        int(row["run_file_id"]): index
        for index, row in enumerate(
            conn.execute(
                "SELECT run_file_id FROM run_files WHERE run_id=? ORDER BY rel_path",
                (run_id,),
            ).fetchall()
        )
    }
    rows = conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rp.run_file_id,
               p.width_pt, p.height_pt, p.crop_x0, p.crop_y0, p.crop_x1,
               p.crop_y1, p.rotation,
               di.full_identifier, di.titleblock_identifier,
               di.normalized_identifier, di.drawing_title, di.revision_issue,
               di.identifier_source,
               (SELECT tf.field_value FROM titleblock_fields tf
                 WHERE tf.run_id = rp.run_id AND tf.page_uid = rp.page_uid
                   AND tf.field_key = 'project_number'
                 ORDER BY tf.field_id LIMIT 1) AS project_number
        FROM run_pages rp
        JOIN pages p ON p.page_uid = rp.page_uid
        LEFT JOIN drawing_identities di
          ON di.run_id = rp.run_id AND di.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        ORDER BY rp.run_file_id, rp.page_index
        """,
        (run_id,),
    ).fetchall()
    out: list[PageRecord] = []
    for row in rows:
        width, height = _stored_frame(row)
        out.append(
            PageRecord(
                family=family,
                cohort=cohort,
                page_uid=str(row["page_uid"]),
                file_index=files.get(int(row["run_file_id"]), -1),
                page_index=int(row["page_index"]),
                page_w=width,
                page_h=height,
                rotation=int(row["rotation"] or 0),
                full_identifier=row["full_identifier"],
                titleblock_identifier=row["titleblock_identifier"],
                normalized_identifier=row["normalized_identifier"],
                drawing_title=row["drawing_title"],
                revision=row["revision_issue"],
                project_number=row["project_number"],
                identifier_source=row["identifier_source"],
            )
        )
    return out


def load_spans(
    conn: sqlite3.Connection, run_id: str
) -> Iterable[SpanRecord]:
    """Stream persisted native spans in reading order for one run."""
    rows = conn.execute(
        """
        SELECT rp.page_uid, s.block_no, s.line_no, s.span_no, s.text,
               s.x0, s.y0, s.x1, s.y1
        FROM text_spans s
        JOIN run_pages rp ON rp.page_uid = s.page_uid
        WHERE rp.run_id = ?
        ORDER BY rp.page_uid, s.block_no, s.line_no, s.span_no
        """,
        (run_id,),
    )
    for row in rows:
        yield SpanRecord(
            page_uid=str(row["page_uid"]),
            block_no=int(row["block_no"]),
            line_no=int(row["line_no"]),
            span_no=int(row["span_no"]),
            text=str(row["text"] or ""),
            x0=float(row["x0"] or 0.0),
            y0=float(row["y0"] or 0.0),
            x1=float(row["x1"] or 0.0),
            y1=float(row["y1"] or 0.0),
        )


# ---------------------------------------------------------------------------
# Geometry: stored frame, coarse buckets and words
# ---------------------------------------------------------------------------


def in_region(
    region: tuple[float, float, float, float],
    x: float,
    y: float,
    width: float,
    height: float,
) -> bool:
    """Region fractions are expressed against the stored-page size."""
    if width <= 0.0 or height <= 0.0:
        return False
    fx = x / width
    fy = y / height
    return region[0] <= fx <= region[2] and region[1] <= fy <= region[3]


def bucket(value: float, size: float) -> int:
    if size <= 0.0:
        return 0
    index = int((value / size) * 10.0)
    return max(0, min(9, index))


def region_spans(
    spans: Sequence[SpanRecord],
    region: tuple[float, float, float, float],
    width: float,
    height: float,
) -> list[SpanRecord]:
    return [
        span
        for span in spans
        if in_region(region, span.cx, span.cy, width, height)
    ]


def spans_to_words(spans: Sequence[SpanRecord]) -> list[WordRecord]:
    """Split persisted spans into word units, preserving reading order.

    The token box is interpolated inside its span box from the character
    offsets; only coarse 0-9 buckets are published, so the approximation cannot
    move a word across a bucket boundary it would not plausibly occupy.
    """
    words: list[WordRecord] = []
    for span in spans:
        text = span.text.strip()
        if not text:
            continue
        length = max(len(span.text), 1)
        for match in re.finditer(r"\S+", span.text):
            token_index = len(words)
            start_ratio = match.start() / length
            end_ratio = match.end() / length
            span_width = span.x1 - span.x0
            words.append(
                WordRecord(
                    text=match.group(0),
                    x0=span.x0 + span_width * start_ratio,
                    x1=span.x0 + span_width * end_ratio,
                    y0=span.y0,
                    y1=span.y1,
                    order=(*span.order, token_index),
                )
            )
    return words


def region_words(
    words: Sequence[WordRecord],
    region: tuple[float, float, float, float],
    width: float,
    height: float,
) -> list[WordRecord]:
    out = []
    for word in words:
        cx = (word.x0 + word.x1) / 2.0
        cy = (word.y0 + word.y1) / 2.0
        if in_region(region, cx, cy, width, height):
            out.append(word)
    return sorted(out, key=lambda word: word.order)


def render_words(
    words: Sequence[WordRecord], width: float, height: float
) -> str:
    entries = []
    for word in words:
        xb = bucket((word.x0 + word.x1) / 2.0, width)
        yb = bucket((word.y0 + word.y1) / 2.0, height)
        text = re.sub(r"[\t\r\n;\[\]]", " ", word.text)
        entries.append(f"{xb},{yb}:{text.strip()}")
    return "; ".join(entry for entry in entries if entry.split(":", 1)[-1])


def _label_keys_for_text(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    stripped = (text or "").strip()
    if not stripped or len(stripped) > 80:
        return hits
    normalized = norm_label(stripped)
    key = LABEL_LOOKUP.get(normalized)
    if key:
        hits.append((key, stripped))
    tokens = [token for token in re.split(r"\s+", stripped) if token]
    parts: list[str] = list(tokens)
    for size in (2, 3):
        for start in range(0, len(tokens) - size + 1):
            parts.append(" ".join(tokens[start : start + size]))
    for part in parts:
        if part == stripped:
            continue
        key = LABEL_LOOKUP.get(norm_label(part))
        if key:
            hits.append((key, part))
    return hits


def label_hits(
    spans: Sequence[SpanRecord],
    region: tuple[float, float, float, float],
    width: float,
    height: float,
) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for span in region_spans(spans, region, width, height):
        for hit in _label_keys_for_text(span.text):
            if hit not in seen:
                seen.add(hit)
                hits.append(hit)
    return hits


def layout_signature(spans: Sequence[SpanRecord], width: float, height: float) -> str:
    keys: set[str] = set()
    for region in (REGION_LOWER_RIGHT, REGION_RIGHT_STRIP):
        keys.update(key for key, _text in label_hits(spans, region, width, height))
    return "+".join(sorted(keys))


def render_labels(hits: Sequence[tuple[str, str]]) -> str:
    return "; ".join(
        f"{key}={re.sub(r'[\t\r\n;\[\]]', ' ', text).strip()}"
        for key, text in hits
    )


# ---------------------------------------------------------------------------
# Deterministic stratified sampling
# ---------------------------------------------------------------------------


def _mark_shared_identifiers(pages: Sequence[PageRecord]) -> set[str]:
    groups: dict[tuple[int, str], set[str]] = defaultdict(set)
    for page in pages:
        normalized = (page.normalized_identifier or "").strip()
        if page.has_titleblock_number and normalized and page.file_index >= 0:
            groups[(page.file_index, normalized)].add(page.page_uid)
    shared: set[str] = set()
    for members in groups.values():
        if len(members) >= 2:
            shared.update(members)
    return shared


def _family_file_queues(candidates: Sequence[PageRecord]) -> dict[str, list[PageRecord]]:
    by_family: dict[str, list[PageRecord]] = defaultdict(list)
    for record in candidates:
        by_family[record.family].append(record)
    queues: dict[str, list[PageRecord]] = {}
    for family, records in by_family.items():
        by_file: dict[int, list[PageRecord]] = defaultdict(list)
        for record in records:
            by_file[record.file_index].append(record)
        for file_records in by_file.values():
            file_records.sort(key=lambda record: record.rank_key)
        file_order = sorted(by_file)
        queue: list[PageRecord] = []
        cursor = {file_index: 0 for file_index in file_order}
        while len(queue) < len(records):
            progressed = False
            for file_index in file_order:
                position = cursor[file_index]
                if position < len(by_file[file_index]):
                    queue.append(by_file[file_index][position])
                    cursor[file_index] = position + 1
                    progressed = True
            if not progressed:
                break
        queues[family] = queue
    return queues


def spread_pick(
    candidates: Sequence[PageRecord],
    quota: int,
    taken: set[str],
    family_counts: dict[str, int],
    cap: int = FAMILY_CAP,
    families: Sequence[str] | None = None,
) -> list[PageRecord]:
    """Pick ``quota`` pages, round-robin over families and interleaved files.

    ``taken`` and ``family_counts`` are mutated so sequential calls keep the
    family cap and never return the same page twice.
    """
    if quota <= 0:
        return []
    queues = _family_file_queues([record for record in candidates if record.page_uid not in taken])
    order = list(families) if families is not None else sorted(queues)
    picked: list[PageRecord] = []
    while len(picked) < quota:
        progressed = False
        for family in order:
            if len(picked) >= quota:
                break
            if family_counts.get(family, 0) >= cap:
                continue
            queue = queues.get(family) or []
            while queue and queue[0].page_uid in taken:
                queue.pop(0)
            if not queue:
                continue
            record = queue.pop(0)
            picked.append(record)
            taken.add(record.page_uid)
            family_counts[family] = family_counts.get(family, 0) + 1
            progressed = True
        if not progressed:
            break
    return picked


@dataclass
class Selection:
    pages: list[SelectedPage]
    stratum_selected: dict[str, int]
    stratum_eligible: dict[str, int]
    shortfalls: list[str]
    uncovered_layouts: list[str] = field(default_factory=list)


def _assign_stratum(
    page: PageRecord,
    shared: set[str],
    stratum_counts: Mapping[str, int],
) -> str | None:
    """First stratum with quota left that this page is eligible for."""
    if (
        page.no_titleblock_number
        and page.family in TEXT_DOCUMENT_FAMILIES
        and stratum_counts.get("no_titleblock_number", 0) < 40
    ):
        return "no_titleblock_number"
    if page.page_uid in shared and stratum_counts.get("shared_identifier", 0) < 20:
        return "shared_identifier"
    if page.revision_nonempty and stratum_counts.get("revision_nonempty", 0) < 20:
        return "revision_nonempty"
    if page.has_titleblock_number and stratum_counts.get("has_titleblock_number", 0) < 40:
        return "has_titleblock_number"
    if page.no_titleblock_number and stratum_counts.get("no_titleblock_number", 0) < 40:
        return "no_titleblock_number"
    return None


def select_sample(
    pages: Sequence[PageRecord],
    signatures: Mapping[str, str] | None = None,
) -> Selection:
    """Deterministic 40/40/20/20 sample with a 12-page family cap.

    When ``signatures`` is supplied, one page per distinguishable label-word
    layout is included first (rarest layouts first), inside the same quotas and
    family cap; coverage shortfalls are reported, never silently dropped.
    """
    allowed = {code for code, _cohort, _root in build_registry()}
    shared = _mark_shared_identifiers(pages)
    eligible: dict[str, list[PageRecord]] = {name: [] for name in _STRATUM_NAMES}
    for page in pages:
        if page.family not in allowed:
            raise ValueError(f"page from unauthorised family: {page.family}")
        if page.no_titleblock_number:
            eligible["no_titleblock_number"].append(page)
        else:
            eligible["has_titleblock_number"].append(page)
        if page.page_uid in shared:
            eligible["shared_identifier"].append(page)
        if page.revision_nonempty:
            eligible["revision_nonempty"].append(page)

    taken: set[str] = set()
    counts: dict[str, int] = defaultdict(int)
    stratum_counts: dict[str, int] = defaultdict(int)
    selected: dict[str, list[PageRecord]] = {name: [] for name in _STRATUM_NAMES}
    shortfalls: list[str] = []
    covered: set[str] = set()

    def take(page: PageRecord, name: str, family_counted: bool = False) -> None:
        selected[name].append(page)
        taken.add(page.page_uid)
        if not family_counted:
            counts[page.family] = counts.get(page.family, 0) + 1
        stratum_counts[name] = stratum_counts.get(name, 0) + 1
        signature = (signatures or {}).get(page.page_uid)
        if signature:
            covered.add(signature)

    # 1. At least 10 no-number pages from the text-document families.
    text_candidates = [
        page
        for page in eligible["no_titleblock_number"]
        if page.family in TEXT_DOCUMENT_FAMILIES
    ]
    text_target = min(TEXT_DOCUMENT_MIN, len(text_candidates))
    if text_target < TEXT_DOCUMENT_MIN:
        shortfalls.append(
            f"text_document_pages:{text_target}<{TEXT_DOCUMENT_MIN}"
        )
    for page in spread_pick(text_candidates, text_target, taken, counts):
        take(page, "no_titleblock_number", family_counted=True)

    # 2. One page per distinguishable label-word layout, rarest first.
    if signatures:
        frequency: dict[str, int] = defaultdict(int)
        for signature in signatures.values():
            if signature:
                frequency[signature] += 1
        represented = set(covered)
        for signature in sorted(frequency, key=lambda value: (frequency[value], value)):
            if signature in represented:
                continue
            candidates = [
                page
                for page in pages
                if signatures.get(page.page_uid) == signature
                and page.page_uid not in taken
                and counts.get(page.family, 0) < FAMILY_CAP
            ]
            candidates.sort(
                key=lambda page: (counts.get(page.family, 0), page.rank_key)
            )
            for page in candidates:
                name = _assign_stratum(page, shared, stratum_counts)
                if name is not None:
                    take(page, name)
                    represented.add(signature)
                    break

    # 3. Fill the scarce classes, then the large classes.
    for name, quota in (
        ("shared_identifier", 20),
        ("revision_nonempty", 20),
        ("has_titleblock_number", 40),
    ):
        picked = spread_pick(
            eligible[name], quota - stratum_counts.get(name, 0), taken, counts
        )
        for page in picked:
            take(page, name, family_counted=True)
        if stratum_counts.get(name, 0) < quota:
            shortfalls.append(f"{name}:{stratum_counts.get(name, 0)}<{quota}")

    # 4. Fill the no-number stratum to 40.
    picked = spread_pick(
        eligible["no_titleblock_number"],
        40 - stratum_counts.get("no_titleblock_number", 0),
        taken,
        counts,
    )
    for page in picked:
        take(page, "no_titleblock_number", family_counted=True)
    if stratum_counts.get("no_titleblock_number", 0) < 40:
        shortfalls.append(
            f"no_titleblock_number:{stratum_counts.get('no_titleblock_number', 0)}<40"
        )

    chosen: list[SelectedPage] = []
    for name in _STRATUM_NAMES:
        for page in selected[name]:
            chosen.append(SelectedPage(record=page, stratum=name))
    # Interleave strata deterministically so the reviewer cannot infer the
    # stratum (and therefore the current extraction result) from row order.
    chosen.sort(
        key=lambda item: hashlib.sha256(
            f"{SEED}|review|{item.record.family}|{item.record.page_uid}".encode("utf-8")
        ).hexdigest()
    )
    uncovered = sorted(
        signature
        for signature in set(signatures.values() if signatures else ())
        if signature and signature not in covered
    )
    if uncovered:
        shortfalls.append(f"layout_coverage:{len(uncovered)}<{len(set(signatures.values()) - {''})}")
    return Selection(
        pages=chosen,
        stratum_selected={name: stratum_counts.get(name, 0) for name in _STRATUM_NAMES},
        stratum_eligible={name: len(eligible[name]) for name in _STRATUM_NAMES},
        shortfalls=shortfalls,
        uncovered_layouts=uncovered,
    )


# ---------------------------------------------------------------------------
# Private sheet
# ---------------------------------------------------------------------------

SHEET_COLUMNS = (
    "sample_id",
    "family",
    "cohort",
    "file_index",
    "page_index",
    "page_w_pt",
    "page_h_pt",
    "rotation",
    "words_lower_right",
    "words_right_strip",
    "labels_lower_right",
    "labels_right_strip",
    "current_number",
    "current_titleblock_number",
    "current_title",
    "current_revision",
    "current_project_number",
    "identifier_source",
    "truth_number",
    "truth_title",
    "truth_revision",
    "truth_project",
    "truth_is_drawing",
)


def build_truth_rows(
    selection: Selection, sampled_spans: Mapping[str, Sequence[SpanRecord]]
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for index, item in enumerate(selection.pages, start=1):
        record = item.record
        spans = list(sampled_spans.get(record.page_uid, ()))
        words = spans_to_words(spans)
        rows.append(
            {
                "sample_id": f"EV9B-{index:03d}",
                "family": record.family,
                "cohort": record.cohort,
                "file_index": str(record.file_index),
                "page_index": str(record.page_index),
                "page_w_pt": f"{record.page_w:.1f}",
                "page_h_pt": f"{record.page_h:.1f}",
                "rotation": str(record.rotation),
                "words_lower_right": render_words(
                    region_words(words, REGION_LOWER_RIGHT, record.page_w, record.page_h),
                    record.page_w,
                    record.page_h,
                ),
                "words_right_strip": render_words(
                    region_words(words, REGION_RIGHT_STRIP, record.page_w, record.page_h),
                    record.page_w,
                    record.page_h,
                ),
                "labels_lower_right": render_labels(
                    label_hits(spans, REGION_LOWER_RIGHT, record.page_w, record.page_h)
                ),
                "labels_right_strip": render_labels(
                    label_hits(spans, REGION_RIGHT_STRIP, record.page_w, record.page_h)
                ),
                "current_number": record.full_identifier or "",
                "current_titleblock_number": record.titleblock_identifier or "",
                "current_title": record.drawing_title or "",
                "current_revision": record.revision or "",
                "current_project_number": record.project_number or "",
                "identifier_source": record.identifier_source or "",
                "truth_number": "",
                "truth_title": "",
                "truth_revision": "",
                "truth_project": "",
                "truth_is_drawing": "",
            }
        )
    return rows


def write_truth_sheet(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(SHEET_COLUMNS),
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in SHEET_COLUMNS})


# ---------------------------------------------------------------------------
# Public result + privacy
# ---------------------------------------------------------------------------

_FORBIDDEN_PUBLIC_PATTERNS = (
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"[A-Za-z]:[\\/]"),
    re.compile(r"\\\\[A-Za-z0-9_.-]+"),
    re.compile(r"\.pdf\b", re.IGNORECASE),
    re.compile(r"\b\d{4,}\b"),
    re.compile(r"@"),
    re.compile(r"(?i)\b(?:file|file:)\b"),
)

# Family codes are published class names (the EV-0A/EV-8A convention) and some
# known codes contain an eight-digit project number. They are allowed as whole
# strings; no other identifier-like value is.
_ALLOWED_CLASS_CODES = frozenset(
    [code for code, _cohort in KNOWN_FAMILIES]
    + [code for code, _cohort in OPEN_BLIND_FAMILIES]
)


def privacy_scan(value: Any) -> dict[str, int]:
    counts = {"urls": 0, "paths": 0, "file_names": 0, "long_numbers": 0, "other": 0}
    if isinstance(value, str):
        if value in _ALLOWED_CLASS_CODES:
            return {}
        if _FORBIDDEN_PUBLIC_PATTERNS[0].search(value):
            counts["urls"] += 1
        if any(pattern.search(value) for pattern in _FORBIDDEN_PUBLIC_PATTERNS[1:4]):
            counts["paths"] += 1
        if _FORBIDDEN_PUBLIC_PATTERNS[3].search(value):
            counts["file_names"] += 1
        if _FORBIDDEN_PUBLIC_PATTERNS[4].search(value):
            counts["long_numbers"] += 1
        if _FORBIDDEN_PUBLIC_PATTERNS[5].search(value):
            counts["other"] += 1
    elif isinstance(value, Mapping):
        for key, item in value.items():
            nested = privacy_scan(str(key))
            for name, number in nested.items():
                counts[name] += number
            nested = privacy_scan(item)
            for name, number in nested.items():
                counts[name] += number
    elif isinstance(value, (list, tuple)):
        for item in value:
            nested = privacy_scan(item)
            for name, number in nested.items():
                counts[name] += number
    return {name: number for name, number in counts.items() if number}


def build_public_result(
    selection: Selection,
    pages: Sequence[PageRecord],
    signatures: Mapping[str, str],
    empty_region_counts: Mapping[str, int],
) -> dict[str, Any]:
    by_family: dict[str, dict[str, Any]] = {}
    for page in pages:
        entry = by_family.setdefault(
            page.family,
            {"family": page.family, "cohort": page.cohort, "eligible_pages": 0},
        )
        entry["eligible_pages"] += 1
    selected_by_family: dict[str, int] = defaultdict(int)
    files_by_family: dict[str, set[int]] = defaultdict(set)
    for item in selection.pages:
        selected_by_family[item.record.family] += 1
        files_by_family[item.record.family].add(item.record.file_index)
    families = []
    for family in sorted(by_family):
        entry = dict(by_family[family])
        entry["selected"] = selected_by_family.get(family, 0)
        entry["files_sampled"] = len(files_by_family.get(family, set()))
        families.append(entry)

    sample_signatures = sorted(
        {
            signatures.get(item.record.page_uid, "")
            for item in selection.pages
        }
        - {""}
    )
    universe_signatures = sorted(
        {signature for signature in signatures.values() if signature}
    )
    sample_without_lower = sum(
        1
        for item in selection.pages
        if item.record.page_uid in empty_region_counts.get("lower_right", set())
    )
    sample_without_strip = sum(
        1
        for item in selection.pages
        if item.record.page_uid in empty_region_counts.get("right_strip", set())
    )
    text_doc_selected = sum(
        1
        for item in selection.pages
        if item.record.family in TEXT_DOCUMENT_FAMILIES
    )
    payload: dict[str, Any] = {
        "phase": PHASE,
        "note": (
            "Counts and class names only. No drawing text, drawing number, "
            "title, project name, file name or path is stored here."
        ),
        "seed": SEED,
        "frame": "stored CropBox-unrotated frame of persisted text_spans",
        "regions": {
            "lower_right": list(REGION_LOWER_RIGHT),
            "right_strip": list(REGION_RIGHT_STRIP),
            "family_cap": FAMILY_CAP,
        },
        "strata": [
            {
                "name": name,
                "quota": quota,
                "eligible": selection.stratum_eligible.get(name, 0),
                "selected": selection.stratum_selected.get(name, 0),
            }
            for name, quota in STRATA
        ],
        "families": families,
        "totals": {
            "selected_pages": len(selection.pages),
            "families_selected": sum(1 for entry in families if entry["selected"]),
            "files_selected": len(
                {(item.record.family, item.record.file_index) for item in selection.pages}
            ),
            "distinct_layouts_sample": len(sample_signatures),
            "distinct_layouts_universe": len(universe_signatures),
            "distinct_layouts_uncovered": len(selection.uncovered_layouts),
            "sample_pages_without_native_text_lower_right": sample_without_lower,
            "sample_pages_without_native_text_right_strip": sample_without_strip,
            "universe_pages_without_native_text_lower_right": len(
                empty_region_counts.get("lower_right", set())
            ),
            "universe_pages_without_native_text_right_strip": len(
                empty_region_counts.get("right_strip", set())
            ),
            "sample_pages_without_labels": sum(
                1 for item in selection.pages if not signatures.get(item.record.page_uid)
            ),
            "universe_pages_without_labels": sum(
                1 for signature in signatures.values() if not signature
            ),
            "text_document_pages_selected": text_doc_selected,
        },
        "layout_signatures_sample": sample_signatures,
        "layout_coverage": {
            "universe": len(universe_signatures),
            "covered": len(sample_signatures),
            "uncovered": list(selection.uncovered_layouts),
        },
        "shortfalls": list(selection.shortfalls),
    }
    payload["privacy_scan"] = privacy_scan(payload)
    return payload


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def build(
    out_path: Path = DEFAULT_OUT,
    sheet_path: Path = DEFAULT_SHEET,
    selection_path: Path = DEFAULT_SELECTION,
    codes: Sequence[str] | None = None,
) -> dict[str, Any]:
    registry = build_registry(codes)
    all_pages: list[PageRecord] = []
    # First pass: page records for sampling; keep each family's root and run.
    root_by_family: dict[str, Path] = {}
    run_by_family: dict[str, str] = {}
    for family, cohort, root in registry:
        conn = _connect_ro(root / DB_FILENAME)
        try:
            run_id = _latest_run(conn)
            family_pages = load_pages(conn, run_id, family, cohort)
            all_pages.extend(family_pages)
            root_by_family[family] = root
            run_by_family[family] = run_id
        finally:
            conn.close()
    if not all_pages:
        raise ValueError("no pages found in registry")

    # Second pass: layout signatures for the universe and the words themselves.
    page_frame = {
        page.page_uid: (page.page_w, page.page_h) for page in all_pages
    }
    # A page with no persisted spans is the raster/outlined class by definition.
    signatures: dict[str, str] = {page_uid: "" for page_uid in page_frame}
    empty_flags: dict[str, set[str]] = {
        "lower_right": set(page_frame),
        "right_strip": set(page_frame),
    }
    spans_by_page: dict[str, list[SpanRecord]] = {}
    for family, run_id in run_by_family.items():
        conn = _connect_ro(root_by_family[family] / DB_FILENAME)
        try:
            current_page: str | None = None
            buffer: list[SpanRecord] = []
            for span in load_spans(conn, run_id):
                if span.page_uid != current_page:
                    if current_page is not None:
                        _finish_page(
                            current_page,
                            buffer,
                            signatures,
                            empty_flags,
                            page_frame,
                            spans_by_page,
                        )
                    current_page = span.page_uid
                    buffer = []
                buffer.append(span)
            if current_page is not None:
                _finish_page(
                    current_page,
                    buffer,
                    signatures,
                    empty_flags,
                    page_frame,
                    spans_by_page,
                )
        finally:
            conn.close()

    selection = select_sample(all_pages, signatures)
    rows = build_truth_rows(selection, spans_by_page)
    write_truth_sheet(sheet_path, rows)

    payload = build_public_result(selection, all_pages, signatures, empty_flags)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    selection_path.parent.mkdir(parents=True, exist_ok=True)
    selection_path.write_text(
        json.dumps(
            {
                "seed": SEED,
                "rows": [
                    {
                        "sample_id": f"EV9B-{index:03d}",
                        "family": item.record.family,
                        "stratum": item.stratum,
                        "page_uid": item.record.page_uid,
                    }
                    for index, item in enumerate(selection.pages, start=1)
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return payload


def _finish_page(
    page_uid: str,
    spans: Sequence[SpanRecord],
    signatures: dict[str, str],
    empty_flags: dict[str, set[str]],
    page_frame: Mapping[str, tuple[float, float]],
    spans_by_page: dict[str, list[SpanRecord]],
) -> None:
    width, height = page_frame.get(page_uid, (0.0, 0.0))
    signatures[page_uid] = layout_signature(spans, width, height)
    if region_spans(spans, REGION_LOWER_RIGHT, width, height):
        empty_flags["lower_right"].discard(page_uid)
    if region_spans(spans, REGION_RIGHT_STRIP, width, height):
        empty_flags["right_strip"].discard(page_uid)
    spans_by_page[page_uid] = list(spans)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EV-9B title-block truth sheet")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--sheet", default=str(DEFAULT_SHEET))
    parser.add_argument("--selection", default=str(DEFAULT_SELECTION))
    args = parser.parse_args(argv)
    payload = build(
        out_path=Path(args.out),
        sheet_path=Path(args.sheet),
        selection_path=Path(args.selection),
    )
    totals = payload["totals"]
    print(
        f"EV-9B: families={len(payload['families'])} "
        f"selected={totals['selected_pages']} "
        f"files={totals['files_selected']}"
    )
    for stratum in payload["strata"]:
        print(
            f"  {stratum['name']}: {stratum['selected']}/{stratum['eligible']} "
            f"(quota {stratum['quota']})"
        )
    print(
        "  layouts sample={} universe={} empty_lower_right={} "
        "empty_right_strip={} text_document={}".format(
            totals["distinct_layouts_sample"],
            totals["distinct_layouts_universe"],
            totals["sample_pages_without_native_text_lower_right"],
            totals["sample_pages_without_native_text_right_strip"],
            totals["text_document_pages_selected"],
        )
    )
    print(f"  privacy_scan={payload['privacy_scan']}")
    print(f"  sheet_rows={totals['selected_pages']}")
    if payload["shortfalls"]:
        print(f"  shortfalls={payload['shortfalls']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
