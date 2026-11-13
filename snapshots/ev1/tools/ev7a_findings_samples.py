"""EV-7A: private annotated crops of the app's REAL findings on untouched sets.

This phase only PRODUCES evidence. It does not judge, does not classify the
images and does not change any production code, schema, rule or user-visible
output. It answers the owner's question by letting the reviewer look at the
findings the application already reports on the real (unplanted) families:

* census: which rule ids (and visual-finding categories) produced findings, with
  which severity and review status, and how many of them carry at least one
  persisted evidence box on a page of the source PDF;
* a deterministic, stratified private sample of those findings;
* one annotated PNG per sampled finding (per evidence page or far-apart box
  cluster, at most three), with the evidence boxes in distinct colours and a
  private legend carrying the finding's own stored message.

**Privacy.** Images and the private index go ONLY under ``%TEMP%\\kilo\\ev7a\\``.
Standard output and ``results_7a.json`` carry counts, rule ids, family codes,
severities and class names only: never drawing text, printed values, titles,
file names, identifiers, project numbers or coordinates. The session never
opens the images.

Data: the EV-0A disposable roots named by ``snapshots/ev0/inventory.json``;
every SQLite connection is ``mode=ro``. The source PDFs are opened read-only via
the run's persisted ``source_root`` (the inventory copy is stale for some
families). Nothing is written to any database or PDF.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import fitz  # PyMuPDF

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402
import ev6b_overlay_samples as ev6b  # noqa: E402
from bim_engine.extraction import PageCoordinateFrame  # noqa: E402

PHASE = "EV-7A"

DB_FILENAME = "bim_review.sqlite3"

#: A rule (or visual category) at or below this many findings is taken whole.
SMALL_RULE_TOTAL = 10
#: Caps for a larger rule, per the phase.
PER_FAMILY_CAP = 6
PER_RULE_CAP = 12
#: Whole-sample cap, per the phase.
TOTAL_CAP = 140
#: At most this many images per finding (``-a/-b/-c``).
MAX_IMAGES = 3
#: Fixed selection seed; the order inside a stratum is a SHA-256 of it.
SELECTION_SEED = "ev7a-2026-11-13"
#: A rule is stopped when more than this share of its renderable samples fails
#: the frame guard.
FRAME_FAILURE_LIMIT = 0.05
#: Boxes farther apart than this are treated as separate image clusters.
CLUSTER_GAP_PT = 200.0

#: Render resolution (160 dpi, the EV-6B renderer).
RENDER_DPI = 160
ZOOM = float(RENDER_DPI) / 72.0
MIN_CROP_PT = 250.0
MAX_CROP_PT = 700.0
CROP_MARGIN_PT = 24.0
#: Blank-image guard (share of non-white pixels behind the crop).
MIN_INK_FRACTION = 0.0005

FRAME_OK = "frame_ok"
FRAME_FAILED = "frame_failed"
#: No persisted box, but the finding names a source page: a whole-page image.
PAGE_OVERVIEW = "page_overview"
#: No persisted box and no resolvable page.
NOT_RENDERABLE = "not_renderable"

FAIL_NO_TEXT = "no_text_in_box"
FAIL_ROTATION_FRAME = "frame_mismatch_rotation"
FAIL_CROPBOX_OFFSET = "cropbox_offset_frame"
FAIL_SOURCE_MISSING = "source_pdf_missing"
FAIL_PAGE_MISSING = "page_location_missing"
FAIL_BLANK = "render_blank_frame"
FAIL_OVERVIEW_NO_TEXT = "no_native_text_on_page"

#: Colours for the evidence boxes, by sorted role name (RGB, 0..1).
ROLE_COLOURS = (
    (1.0, 0.0, 0.0),
    (0.0, 0.2, 1.0),
    (0.0, 0.65, 0.0),
    (0.75, 0.0, 0.75),
    (1.0, 0.5, 0.0),
    (0.0, 0.6, 0.7),
)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def selection_hash(seed: str, family: str, key: str) -> str:
    """A stable order inside a stratum (never a data value)."""

    return hashlib.sha256(f"{seed}|{family}|{key}".encode("utf-8")).hexdigest()


def signal_label(rule_id: str, visual: bool = False) -> str:
    """A published signal name: a rule id or ``visual:<category>``."""

    return f"visual:{rule_id}" if visual else rule_id


def _box_has_words(words: Iterable[Sequence[Any]], box: Sequence[float]) -> bool:
    """True when at least one non-empty native word intersects ``box``."""

    x0, y0, x1, y1 = (float(value) for value in box)
    for word in words:
        if len(word) < 5:
            continue
        wx0, wy0, wx1, wy1 = (float(word[0]), float(word[1]), float(word[2]), float(word[3]))
        if wx1 < x0 or wx0 > x1:
            continue
        if wy1 < y0 or wy0 > y1:
            continue
        if str(word[4] or "").strip():
            return True
    return False


def box_text_status(
    words: Sequence[Sequence[Any]],
    box: Sequence[float],
    frame: PageCoordinateFrame,
    crop_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[str, str | None]:
    """``(status, failure_class)`` for a persisted evidence box.

    The phase's guard is *non-empty native text under the box* (not the
    annotation's digits, because a finding's evidence box can point at an
    identifier, a level marker or a dimension value alike). The two known frame
    mistakes are still classified instead of guessed: a display-frame box on a
    rotated page, or a raw CropBox-offset box.
    """

    if _box_has_words(words, box):
        return FRAME_OK, None
    if frame.rotation and _box_has_words(ev6b._display_words(words, frame), box):
        return FRAME_FAILED, FAIL_ROTATION_FRAME
    if crop_origin != (0.0, 0.0):
        shifted = (
            float(box[0]) + crop_origin[0],
            float(box[1]) + crop_origin[1],
            float(box[2]) + crop_origin[0],
            float(box[3]) + crop_origin[1],
        )
        if _box_has_words(words, shifted):
            return FRAME_FAILED, FAIL_CROPBOX_OFFSET
    return FRAME_FAILED, FAIL_NO_TEXT


def _union(boxes: Sequence[Sequence[float]]) -> tuple[float, float, float, float]:
    return (
        min(float(box[0]) for box in boxes),
        min(float(box[1]) for box in boxes),
        max(float(box[2]) for box in boxes),
        max(float(box[3]) for box in boxes),
    )


def _gap(lhs: Sequence[float], rhs: Sequence[float]) -> float:
    """Axis gaps between two boxes (0 when they overlap on both axes)."""

    dx = max(0.0, max(float(lhs[0]), float(rhs[0])) - min(float(lhs[2]), float(rhs[2])))
    dy = max(0.0, max(float(lhs[1]), float(rhs[1])) - min(float(lhs[3]), float(rhs[3])))
    return max(dx, dy)


def cluster_boxes(
    boxes: Sequence[Sequence[float]], gap: float = CLUSTER_GAP_PT
) -> list[list[Sequence[float]]]:
    """Greedy spatial clusters: boxes within ``gap`` pt join one cluster.

    A finding whose evidence is far apart on one sheet is therefore rendered as
    more than one image instead of one crop that clips the evidence.
    """

    ordered = sorted(boxes, key=lambda box: (float(box[1]), float(box[0])))
    clusters: list[list[Sequence[float]]] = []
    unions: list[tuple[float, float, float, float]] = []
    for box in ordered:
        placed = False
        for index, union in enumerate(unions):
            if _gap(union, box) <= gap:
                clusters[index].append(box)
                unions[index] = _union([union, box])
                placed = True
                break
        if not placed:
            clusters.append([box])
            unions.append(_union([box]))
    return clusters


def plan_images(
    boxes_by_page: Mapping[str, Sequence[Sequence[float]]],
    page_order: Mapping[str, int] | None = None,
    max_images: int = MAX_IMAGES,
) -> list[tuple[str, list[Sequence[float]]]]:
    """At most ``max_images`` ``(page_uid, boxes)`` crops, largest cluster first.

    Pages are visited in ascending document order; inside a page the clusters
    are ordered by size (then top-left position) so the choice is deterministic.
    """

    order = page_order or {}
    plan: list[tuple[str, list[Sequence[float]]]] = []
    for page_uid in sorted(
        boxes_by_page, key=lambda item: (order.get(item, 10**9), item)
    ):
        clusters = cluster_boxes(boxes_by_page[page_uid])
        clusters.sort(key=lambda items: (-len(items), float(_union(items)[1]), float(_union(items)[0])))
        for cluster in clusters:
            plan.append((page_uid, cluster))
    return plan[:max_images]


def crop_for_cluster(
    cluster: Sequence[Sequence[float]],
    page_width: float,
    page_height: float,
) -> tuple[float, float, float, float]:
    """The EV-6B crop around a cluster of evidence boxes."""

    union = _union(cluster)
    points = [(float(box[0]), float(box[1])) for box in cluster] + [
        (float(box[2]), float(box[3])) for box in cluster
    ]
    return ev6b.crop_box(union, points, page_width, page_height)


def legend_text(record: "SignalRecord", limit_title: int = 90, limit_summary: int = 150) -> list[str]:
    """The private legend lines (rule id, severity and the stored message)."""

    lines = [
        f"{record.sample_id}  {record.signal}  {record.severity}",
        f"review: {record.review_status}",
    ]
    if record.title_is:
        lines.append(record.title_is[:limit_title])
    if record.summary_is:
        lines.append(record.summary_is[:limit_summary])
    return lines


def _legend(
    target: "fitz.Page", lines: Sequence[str], width: float
) -> None:
    """Wrap the legend to the image width and draw it with EV-6B's helper."""

    if not lines:
        return
    # EV-6B's legend box is 260 pt wide at font size 8 (~4.6 pt per character).
    chars = max(30, min(58, int(width / 4.6)))
    wrapped: list[str] = []
    for line in lines:
        text = str(line)
        while len(text) > chars:
            cut = text.rfind(" ", 0, chars)
            cut = cut if cut > 10 else chars
            wrapped.append(text[:cut])
            text = text[cut:].lstrip()
        wrapped.append(text)
    ev6b._legend(target, wrapped)


# ---------------------------------------------------------------------------
# Persisted-row reading (read-only)
# ---------------------------------------------------------------------------


@dataclass
class FamilyData:
    family: str
    available: bool
    run_completed: bool = False
    pages: int = 0
    source_root: Path | None = None
    page_locations: dict[str, tuple[str, int]] = field(default_factory=dict)
    page_frames: dict[str, tuple[int, tuple[float, float, float, float]]] = field(
        default_factory=dict
    )
    page_order: dict[str, int] = field(default_factory=dict)
    signals: list["SignalRecord"] = field(default_factory=list)
    findings_current: int = 0
    visual_findings_current: int = 0


@dataclass
class SignalRecord:
    """One current finding (or visual finding), value-free."""

    signal: str
    family: str
    severity: str
    review_status: str
    key: str
    title_is: str = ""
    summary_is: str = ""
    boxes_by_page: dict[str, list[tuple[float, float, float, float]]] = field(
        default_factory=dict
    )
    page_roles: dict[str, list[str]] = field(default_factory=dict)
    source_pages: tuple[str, ...] = ()
    sample_id: str = ""
    status: str = ""
    status_class: str | None = None
    images: list[str] = field(default_factory=list)
    image_plans: list[tuple[str, list[Sequence[float]]]] = field(default_factory=list)

    def evidence_pages(self) -> tuple[str, ...]:
        return tuple(self.boxes_by_page)

    def crop_pages(self) -> tuple[str, ...]:
        """The pages this record would render (boxes first, else source page)."""

        if self.boxes_by_page:
            return tuple(page for page, _boxes in self.plan_images())
        return self.source_pages[:1]

    def plan_images(self) -> list[tuple[str, list[Sequence[float]]]]:
        return plan_images(self.boxes_by_page, self.page_order_map())

    def page_order_map(self) -> Mapping[str, int]:
        return self._page_order

    _page_order: dict[str, int] = field(default_factory=dict)

    def set_page_order(self, order: Mapping[str, int]) -> None:
        self._page_order = dict(order)

    def sort_key(self) -> tuple[str, str, str]:
        return (self.signal, self.family, self.key)


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(
        f"file:{Path(data_root) / DB_FILENAME}?mode=ro", uri=True
    )
    conn.row_factory = sqlite3.Row
    return conn


def latest_completed_run(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT run_id, source_root, total_pages, status FROM runs "
        "WHERE status = 'completed' ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()


def latest_detection_id(conn: sqlite3.Connection, run_id: str) -> str | None:
    row = conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row[0]) if row else None


def load_family(family: str, entry: Mapping[str, Any]) -> FamilyData:
    db = Path(str(entry["data_root"])) / DB_FILENAME
    if not db.exists():
        return FamilyData(family=family, available=False)
    conn = _open_ro(Path(str(entry["data_root"])))
    try:
        run = latest_completed_run(conn)
        if run is None:
            return FamilyData(family=family, available=False)
        run_id = str(run["run_id"])
        source_root = Path(str(run["source_root"])) if run["source_root"] else None
        page_locations: dict[str, tuple[str, int]] = {}
        page_frames: dict[str, tuple[int, tuple[float, float, float, float]]] = {}
        page_order: dict[str, int] = {}
        resolvable: set[str] = set()
        file_cache: dict[str, bool] = {}
        for row in conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.rel_path, p.rotation, "
            "p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1 "
            "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "LEFT JOIN pages p ON p.page_uid = rp.page_uid WHERE rp.run_id = ?",
            (run_id,),
        ):
            page_uid = str(row["page_uid"])
            rel_path = str(row["rel_path"])
            page_locations[page_uid] = (rel_path, int(row["page_index"]))
            page_order[page_uid] = int(row["page_index"])
            if source_root is not None:
                if rel_path not in file_cache:
                    file_cache[rel_path] = (source_root / rel_path).exists()
                if file_cache[rel_path]:
                    resolvable.add(page_uid)
            try:
                frame = (
                    float(row["crop_x0"]),
                    float(row["crop_y0"]),
                    float(row["crop_x1"]),
                    float(row["crop_y1"]),
                )
            except (TypeError, ValueError):
                continue
            page_frames[page_uid] = (int(row["rotation"] or 0), frame)
        detection_id = latest_detection_id(conn, run_id)
        findings = _current_findings(conn, run_id, detection_id)
        evidence = _evidence_rows(conn, [int(item["finding_id"]) for item in findings])
        drawing_pages = _drawing_pages(
            conn, [int(item["finding_id"]) for item in findings]
        )
        records = _finding_records(
            findings, evidence, drawing_pages, page_order, resolvable
        )
        records.extend(_visual_records(conn, run_id, page_order, resolvable))
        for record in records:
            record.family = family
            record.set_page_order(page_order)
        return FamilyData(
            family=family,
            available=True,
            run_completed=str(run["status"]) == "completed",
            pages=int(run["total_pages"] or len(page_locations)),
            source_root=source_root,
            page_locations=page_locations,
            page_frames=page_frames,
            page_order=page_order,
            signals=records,
            findings_current=len(findings),
            visual_findings_current=sum(1 for r in records if r.signal.startswith("visual:")),
        )
    finally:
        conn.close()


def _current_findings(
    conn: sqlite3.Connection, run_id: str, detection_id: str | None
) -> list[dict[str, Any]]:
    sql = (
        "SELECT finding_id, rule_id, severity, review_status, category, "
        "title_is, summary_is, finding_fingerprint "
        "FROM findings WHERE run_id = ?"
    )
    args: list[Any] = [run_id]
    if detection_id is not None:
        sql += " AND last_seen_detection_id = ?"
        args.append(detection_id)
    return [dict(row) for row in conn.execute(sql, args)]


def _evidence_rows(
    conn: sqlite3.Connection, finding_ids: Sequence[int]
) -> list[dict[str, Any]]:
    if not finding_ids:
        return []
    placeholders = ",".join("?" for _ in finding_ids)
    return [
        dict(row)
        for row in conn.execute(
            "SELECT finding_id, side, role, page_uid, x0, y0, x1, y1, "
            "block_no, line_no, span_no, anchor_text "
            f"FROM finding_evidence WHERE finding_id IN ({placeholders}) "
            "ORDER BY finding_id, ordinal, evidence_id",
            list(finding_ids),
        )
    ]


def _drawing_pages(
    conn: sqlite3.Connection, finding_ids: Sequence[int]
) -> dict[int, list[str]]:
    """Page-level locators persisted in ``finding_drawings`` (never a box)."""

    if not finding_ids:
        return {}
    placeholders = ",".join("?" for _ in finding_ids)
    out: dict[int, list[str]] = defaultdict(list)
    for row in conn.execute(
        "SELECT finding_id, page_uid FROM finding_drawings "
        f"WHERE finding_id IN ({placeholders}) AND page_uid IS NOT NULL "
        "ORDER BY finding_id, ordinal, drawing_link_id",
        list(finding_ids),
    ):
        page_uid = str(row["page_uid"])
        if page_uid not in out[int(row["finding_id"])]:
            out[int(row["finding_id"])].append(page_uid)
    return dict(out)


def _finding_records(
    findings: Sequence[Mapping[str, Any]],
    evidence: Sequence[Mapping[str, Any]],
    drawing_pages: Mapping[int, Sequence[str]],
    page_order: Mapping[str, int],
    resolvable: set[str],
) -> list[SignalRecord]:
    boxes: dict[int, dict[str, list[tuple[float, float, float, float]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    roles: dict[int, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for row in evidence:
        page_uid = str(row.get("page_uid") or "")
        if not page_uid:
            continue
        try:
            box = (
                float(row["x0"]),
                float(row["y0"]),
                float(row["x1"]),
                float(row["y1"]),
            )
        except (TypeError, ValueError):
            continue
        finding_id = int(row["finding_id"])
        boxes[finding_id][page_uid].append(box)
        roles[finding_id][page_uid].append(str(row.get("role") or ""))
    records: list[SignalRecord] = []
    for finding in findings:
        finding_id = int(finding["finding_id"])
        record = SignalRecord(
            signal=str(finding["rule_id"]),
            family="",
            severity=str(finding["severity"] or ""),
            review_status=str(finding["review_status"] or ""),
            key=str(finding["finding_fingerprint"] or finding_id),
            title_is=str(finding["title_is"] or ""),
            summary_is=str(finding["summary_is"] or ""),
            boxes_by_page={
                page: sorted(items) for page, items in boxes.get(finding_id, {}).items()
            },
            page_roles={
                page: sorted(items) for page, items in roles.get(finding_id, {}).items()
            },
        )
        if record.boxes_by_page:
            # Keep only boxes on resolvable source pages: a box whose page file
            # is missing cannot be rendered or verified.
            record.boxes_by_page = {
                page: items
                for page, items in record.boxes_by_page.items()
                if page in page_order and page in resolvable
            }
        if not record.boxes_by_page:
            record.source_pages = tuple(
                page
                for page in dict.fromkeys(drawing_pages.get(finding_id, ()))
                if page in resolvable
            )
        record.set_page_order(page_order)
        records.append(record)
    return records


def _visual_records(
    conn: sqlite3.Connection,
    run_id: str,
    page_order: Mapping[str, int],
    resolvable: set[str],
) -> list[SignalRecord]:
    rows = conn.execute(
        "SELECT vf.visual_finding_id, vf.category, vf.severity, vf.review_status, "
        "vf.fingerprint, vf.title_is, vf.summary_is, vf.source_page_uid, "
        "vf.target_page_uids_json "
        "FROM visual_findings vf JOIN visual_runs vr "
        "ON vr.visual_run_id = vf.visual_run_id WHERE vr.run_id = ?",
        (run_id,),
    ).fetchall()
    records: list[SignalRecord] = []
    for row in rows:
        pages: list[str] = []
        source_page = str(row["source_page_uid"] or "")
        if source_page:
            pages.append(source_page)
        targets = ev2a._json(row["target_page_uids_json"])
        if isinstance(targets, list):
            pages.extend(str(item) for item in targets if item)
        pages = [page for page in dict.fromkeys(pages) if page in resolvable]
        record = SignalRecord(
            signal=signal_label(str(row["category"]), visual=True),
            family="",
            severity=str(row["severity"] or ""),
            review_status=str(row["review_status"] or ""),
            key=str(row["fingerprint"] or row["visual_finding_id"]),
            title_is=str(row["title_is"] or ""),
            summary_is=str(row["summary_is"] or ""),
            source_pages=tuple(pages),
        )
        record.set_page_order(page_order)
        records.append(record)
    return records


# ---------------------------------------------------------------------------
# Census
# ---------------------------------------------------------------------------


def build_census(families: Sequence[FamilyData]) -> dict[str, Any]:
    """The public census: per signal and severity, with/without a source box."""

    per_signal: dict[str, dict[str, Any]] = {}
    per_family: dict[str, dict[str, Any]] = {}
    severity_totals: Counter = Counter()
    review_totals: Counter = Counter()
    total = 0
    findings_total = 0
    visual_total = 0
    with_box = 0
    for data in families:
        family_counts = {
            "findings": int(data.findings_current),
            "visual_findings": int(data.visual_findings_current),
            "pages": int(data.pages),
            "with_source_box": 0,
            "without_source_box": 0,
        }
        for record in data.signals:
            record.family = data.family
            total += 1
            if record.signal.startswith("visual:"):
                visual_total += 1
            else:
                findings_total += 1
            has_box = bool(record.boxes_by_page)
            if has_box:
                with_box += 1
                family_counts["with_source_box"] += 1
            else:
                family_counts["without_source_box"] += 1
            severity_totals[record.severity or "unstated"] += 1
            review_totals[record.review_status or "unstated"] += 1
            block = per_signal.setdefault(
                record.signal,
                {
                    "total": 0,
                    "by_severity": Counter(),
                    "by_review_status": Counter(),
                    "by_family": Counter(),
                    "with_source_box": 0,
                    "without_source_box": 0,
                    "visual": record.signal.startswith("visual:"),
                },
            )
            block["total"] += 1
            block["by_severity"][record.severity or "unstated"] += 1
            block["by_review_status"][record.review_status or "unstated"] += 1
            block["by_family"][data.family] += 1
            block["with_source_box" if has_box else "without_source_box"] += 1
        per_family[data.family] = family_counts
    signals: dict[str, Any] = {}
    for signal in sorted(per_signal):
        block = per_signal[signal]
        signals[signal] = {
            "total": int(block["total"]),
            "by_severity": {
                key: int(value) for key, value in sorted(block["by_severity"].items())
            },
            "by_review_status": {
                key: int(value)
                for key, value in sorted(block["by_review_status"].items())
            },
            "by_family": {
                key: int(value) for key, value in sorted(block["by_family"].items())
            },
            "with_source_box": int(block["with_source_box"]),
            "without_source_box": int(block["without_source_box"]),
            "visual": bool(block["visual"]),
        }
    return {
        "families": {key: per_family[key] for key in sorted(per_family)},
        "signals": signals,
        "totals": {
            "signals": len(signals),
            "findings": int(findings_total),
            "visual_findings": int(visual_total),
            "signals_counted": int(total),
            "with_source_box": int(with_box),
            "without_source_box": int(total - with_box),
            "by_severity": {key: int(value) for key, value in sorted(severity_totals.items())},
            "by_review_status": {
                key: int(value) for key, value in sorted(review_totals.items())
            },
        },
    }


# ---------------------------------------------------------------------------
# Deterministic sample
# ---------------------------------------------------------------------------


def _pages_of(record: SignalRecord) -> tuple[str, ...]:
    if record.boxes_by_page:
        return tuple(record.boxes_by_page)
    return record.source_pages


def select_sample(
    records: Sequence[SignalRecord],
    seed: str = SELECTION_SEED,
    total_cap: int = TOTAL_CAP,
) -> list[SignalRecord]:
    """The phase's stratified sample: small rules whole, large rules capped.

    * A signal with ``SMALL_RULE_TOTAL`` or fewer findings is taken whole.
    * A larger signal takes at most ``PER_FAMILY_CAP`` per family and
      ``PER_RULE_CAP`` in total, round-robin across families, never two
      findings from the same page.
    * The order is a SHA-256 of a fixed seed and the finding fingerprint, so the
      sample is deterministic and never depends on a printed value.
    """

    by_signal: dict[str, list[SignalRecord]] = defaultdict(list)
    for record in records:
        by_signal[record.signal].append(record)
    selected: list[SignalRecord] = []
    for signal in sorted(by_signal):
        items = by_signal[signal]
        if len(items) <= SMALL_RULE_TOTAL:
            selected.extend(
                sorted(items, key=lambda item: selection_hash(seed, item.family, item.key))
            )
            continue
        by_family: dict[str, list[SignalRecord]] = defaultdict(list)
        for item in items:
            by_family[item.family].append(item)
        queues = {
            family: sorted(
                values, key=lambda item: selection_hash(seed, item.family, item.key)
            )
            for family, values in by_family.items()
        }
        used_pages: set[str] = set()
        per_family: Counter = Counter()
        taken = 0
        while taken < PER_RULE_CAP:
            progressed = False
            for family in sorted(queues):
                if per_family[family] >= PER_FAMILY_CAP:
                    continue
                pool = queues[family]
                pick = None
                for candidate in pool:
                    pages = _pages_of(candidate)
                    if pages and used_pages.intersection(pages):
                        continue
                    pick = candidate
                    break
                if pick is None:
                    continue
                pool.remove(pick)
                pages = _pages_of(pick)
                used_pages.update(pages)
                per_family[family] += 1
                selected.append(pick)
                taken += 1
                progressed = True
                if taken >= PER_RULE_CAP:
                    break
            if not progressed:
                break
    if len(selected) > total_cap:
        # Deterministic trim that keeps small signals first (they are the rare,
        # owner-relevant ones) and never drops a whole small signal.
        small: list[SignalRecord] = []
        large: list[SignalRecord] = []
        counts = Counter(record.signal for record in records)
        for record in selected:
            (small if counts[record.signal] <= SMALL_RULE_TOTAL else large).append(record)
        large.sort(key=lambda item: selection_hash(seed, item.family, item.key))
        selected = small + large[: max(0, total_cap - len(small))]
    selected.sort(key=lambda item: item.sort_key())
    for index, record in enumerate(selected, start=1):
        record.sample_id = f"F-{index:02d}"
    return selected


def stratum_sizes(records: Sequence[SignalRecord]) -> dict[str, Any]:
    populations: Counter = Counter()
    per_family: dict[str, Counter] = defaultdict(Counter)
    for record in records:
        populations[record.signal] += 1
        per_family[record.signal][record.family] += 1
    out: dict[str, Any] = {}
    for signal in sorted(populations):
        out[signal] = {
            "population": int(populations[signal]),
            "whole": bool(populations[signal] <= SMALL_RULE_TOTAL),
            "by_family": {
                key: int(value) for key, value in sorted(per_family[signal].items())
            },
        }
    return out


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


@dataclass
class PageContext:
    page: Any
    frame: PageCoordinateFrame
    crop_origin: tuple[float, float]
    width: float
    height: float


class PageOpener:
    """Open a family's source PDFs read-only and hand out page contexts."""

    def __init__(self, data: FamilyData):
        self.data = data
        self._docs: dict[str, Any] = {}

    def __enter__(self) -> "PageOpener":
        return self

    def __exit__(self, *exc: Any) -> None:
        for doc in self._docs.values():
            try:
                doc.close()
            finally:
                pass
        self._docs.clear()

    def document(self, rel_path: str) -> Any:
        doc = self._docs.get(rel_path)
        if doc is None:
            if self.data.source_root is None:
                raise FileNotFoundError("source_root")
            doc = fitz.open(str(Path(str(self.data.source_root)) / rel_path))
            self._docs[rel_path] = doc
        return doc

    def context(self, page_uid: str) -> PageContext | None:
        location = self.data.page_locations.get(page_uid)
        frame_info = self.data.page_frames.get(page_uid)
        if location is None or frame_info is None:
            return None
        rel_path, page_index = location
        doc = self.document(rel_path)
        page = doc[int(page_index)]
        rotation, crop = frame_info
        frame = PageCoordinateFrame(
            width=float(crop[2] - crop[0]),
            height=float(crop[3] - crop[1]),
            rotation=rotation,
        )
        return PageContext(
            page=page,
            frame=frame,
            crop_origin=(float(crop[0]), float(crop[1])),
            width=float(crop[2] - crop[0]),
            height=float(crop[3] - crop[1]),
        )


def _role_colours(record: SignalRecord) -> dict[str, tuple[float, float, float]]:
    roles = sorted(
        {
            role
            for page_roles in record.page_roles.values()
            for role in page_roles
            if role
        }
        or {"evidence"}
    )
    return {
        role: ROLE_COLOURS[index % len(ROLE_COLOURS)]
        for index, role in enumerate(roles)
    }


def _page_roles(record: SignalRecord, page_uid: str) -> list[str]:
    return record.page_roles.get(page_uid, [])


def _image_plan(record: SignalRecord) -> list[tuple[str, list[Sequence[float]]]]:
    """The planned crops, or one whole-page locator when no box is persisted."""

    if record.boxes_by_page:
        return record.plan_images()
    if record.source_pages:
        return [(record.source_pages[0], [])]
    return []


def guard_record(opener: PageOpener, record: SignalRecord) -> tuple[str, str | None]:
    """``(status, failure_class)`` without rendering anything.

    A finding with no persisted box but a resolved source page is guarded as an
    overview (the page must carry native text); it is reported as
    ``page_overview`` rather than as a box-verified crop.
    """

    plan = _image_plan(record)
    if not plan:
        return NOT_RENDERABLE, None
    for page_uid, boxes in plan:
        context = opener.context(page_uid)
        if context is None:
            return FRAME_FAILED, FAIL_PAGE_MISSING
        words = context.page.get_text("words")
        if boxes:
            status, failure = box_text_status(
                words, boxes[0], context.frame, context.crop_origin
            )
            if status != FRAME_OK:
                return FRAME_FAILED, failure
        elif not _box_has_words(words, (0.0, 0.0, context.width, context.height)):
            return FRAME_FAILED, FAIL_OVERVIEW_NO_TEXT
    return PAGE_OVERVIEW if not record.boxes_by_page else FRAME_OK, None


def render_record(
    opener: PageOpener,
    record: SignalRecord,
    images_dir: Path,
) -> tuple[list[str], str, str | None]:
    """Render the planned images for one finding.

    Returns ``(image_paths, status, failure_class)``. A failed guard produces no
    images for the finding (the EV-6B rule), so a class is always reported.
    """

    plan = _image_plan(record)
    if not plan:
        return [], NOT_RENDERABLE, None

    contexts: list[tuple[str, list[Sequence[float]], PageContext]] = []
    for page_uid, boxes in plan:
        context = opener.context(page_uid)
        if context is None:
            return [], FRAME_FAILED, FAIL_PAGE_MISSING
        contexts.append((page_uid, boxes, context))
        words = context.page.get_text("words")
        if boxes:
            status, failure = box_text_status(
                words, boxes[0], context.frame, context.crop_origin
            )
            if status != FRAME_OK:
                return [], FRAME_FAILED, failure
        elif not _box_has_words(words, (0.0, 0.0, context.width, context.height)):
            return [], FRAME_FAILED, FAIL_OVERVIEW_NO_TEXT

    colours = _role_colours(record)
    images: list[str] = []
    for index, (page_uid, boxes, context) in enumerate(contexts):
        suffix = "" if len(contexts) == 1 else f"-{'abc'[index]}"
        image_path = images_dir / f"{record.sample_id}{suffix}.png"
        if boxes:
            crop = crop_for_cluster(boxes, context.width, context.height)
        else:
            crop = (0.0, 0.0, context.width, context.height)
        display = context.frame.to_display_box(crop)
        pixmap = context.page.get_pixmap(
            matrix=fitz.Matrix(ZOOM, ZOOM), clip=fitz.Rect(display), alpha=False
        )
        if ev6b.ink_fraction(pixmap) <= MIN_INK_FRACTION:
            return [], FRAME_FAILED, FAIL_BLANK
        out_doc = fitz.open()
        try:
            out_page = out_doc.new_page(
                width=float(pixmap.width), height=float(pixmap.height)
            )
            out_page.insert_image(out_page.rect, stream=pixmap.tobytes("png"))
            origin = (display[0], display[1])
            for box_index, box in enumerate(boxes):
                roles = _page_roles(record, page_uid)
                role = roles[box_index] if box_index < len(roles) else "evidence"
                colour = colours.get(role or "evidence", ROLE_COLOURS[0])
                stored = (
                    (float(box[0]), float(box[1])),
                    (float(box[2]), float(box[1])),
                    (float(box[2]), float(box[3])),
                    (float(box[0]), float(box[3])),
                )
                for start, end in zip(stored, stored[1:] + stored[:1]):
                    begin = context.frame.to_display_point(*start)
                    finish = context.frame.to_display_point(*end)
                    ev6b._drawn_line(out_page, colour, begin, finish, origin, width=1.3)
            _legend(out_page, legend_text(record), out_page.rect.width)
            image_path.parent.mkdir(parents=True, exist_ok=True)
            out_page.get_pixmap(alpha=False).save(str(image_path))
        finally:
            out_doc.close()
        images.append(str(image_path))
    return images, PAGE_OVERVIEW if not record.boxes_by_page else FRAME_OK, None


# ---------------------------------------------------------------------------
# Sample production
# ---------------------------------------------------------------------------


def load_families(inventory_path: Path) -> list[FamilyData]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    entries = ev2d.native_entries(inventory)
    families: list[FamilyData] = []
    for family, entry in entries:
        families.append(load_family(family, entry))
    return families


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def _public_payload(
    families: Sequence[FamilyData],
    sampled: Sequence[SignalRecord],
    strata: Mapping[str, Any],
    frame_by_signal: Mapping[str, Mapping[str, Any]],
    images_by_signal: Mapping[str, int],
) -> dict[str, Any]:
    sampled_by_signal: Counter = Counter()
    sampled_by_family: Counter = Counter()
    for record in sampled:
        sampled_by_signal[record.signal] += 1
        sampled_by_family[record.family] += 1
    frame_payload: dict[str, Any] = {}
    for signal in sorted(frame_by_signal):
        values = frame_by_signal[signal]
        frame_payload[signal] = {
            "sampled": int(values.get("sampled", 0)),
            "with_source_box": int(values.get("with_source_box", 0)),
            "frame_ok": int(values.get(FRAME_OK, 0)),
            "frame_failed": int(values.get(FRAME_FAILED, 0)),
            "page_overview": int(values.get(PAGE_OVERVIEW, 0)),
            "not_renderable": int(values.get(NOT_RENDERABLE, 0)),
            "images": int(images_by_signal.get(signal, 0)),
            "rule_stopped": bool(values.get("rule_stopped", False)),
            "frame_failed_classes": {
                key.split(".", 1)[1]: int(count)
                for key, count in sorted(values.items())
                if key.startswith("class.") and count
            },
        }
    return {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, rule ids, family codes, severities and class names only. "
            "The annotated images and the private index (page locations, boxes, "
            "identifiers, stored finding text) stay under the temporary root and "
            "were not copied here. No judgement of any image is recorded."
        ),
        "method": {
            "population": (
                "current findings (last_seen_detection_id = latest detection) of "
                "the latest completed run of each of the 10 native families, plus "
                "the visual findings of the visual runs of that run"
            ),
            "with_source_box": (
                "the finding has at least one finding_evidence row with a page "
                "uid that resolves through run_pages/run_files to the source PDF"
            ),
            "sampling": (
                "deterministic; a signal with 10 or fewer findings is taken "
                "whole, a larger signal takes at most 6 per family and 12 in "
                "total, round-robin across families, never two findings from the "
                "same page; the order is SHA-256 of a fixed seed and the finding "
                "fingerprint; whole sample capped at 140"
            ),
            "rendering": (
                "EV-6B renderer (PyMuPDF 160 dpi, persisted unrotated CropBox "
                "frame); crop around the evidence-box cluster, ~250 pt square "
                "enlarged to the boxes, capped at 700 pt per side; one image per "
                "evidence page or far-apart cluster, at most 3 per finding; "
                "evidence boxes in distinct colours by role"
            ),
            "page_overview": (
                "a finding with no persisted evidence box but a resolved source "
                "page is rendered as a whole-page image (locator only); this is "
                "not a box-verified crop and the 700 pt cap does not apply"
            ),
            "frame_guard": (
                "non-empty native text under the first evidence box in the "
                "persisted frame, with the two known frame mistakes classified; "
                "a signal with more than 5 percent guard failures is stopped and "
                "only the failure class is reported"
            ),
        },
        "not_established": [
            "no human has opened or adjudicated any image in this session",
            "the images are evidence for the reviewer, not a classification",
            "a frame guard pass is not proof that the finding is correct",
            "the sample is small, selected for coverage and not a statistical sample",
            "the page-overview locators are not box-verified evidence",
        ],
        "census": build_census(families),
        "strata": dict(strata),
        "sampled": {
            "total": len(sampled),
            "by_signal": {key: int(value) for key, value in sorted(sampled_by_signal.items())},
            "by_family": {key: int(value) for key, value in sorted(sampled_by_family.items())},
        },
        "frame": frame_payload,
        "images": {
            "total": int(sum(images_by_signal.values())),
            "by_signal": {
                key: int(value) for key, value in sorted(images_by_signal.items())
            },
        },
    }


def samples(
    inventory_path: Path,
    temp_root: Path,
    out_path: Path,
    renderer: Callable[[PageOpener, SignalRecord, Path], tuple[list[str], str, str | None]] | None = None,
) -> dict[str, Any]:
    families = load_families(Path(inventory_path))
    records: list[SignalRecord] = []
    for data in families:
        records.extend(data.signals)
    strata = stratum_sizes(records)
    sampled = select_sample(records)

    # Pass 1: guard every sample (no render). Pass 2: render only the signals
    # that are not stopped, so a failing signal leaves no half-rendered images.
    frame_by_signal: dict[str, dict[str, Any]] = defaultdict(Counter)
    guard: dict[str, tuple[str, str | None]] = {}
    by_family = {data.family: data for data in families}
    images_dir = Path(temp_root) / "images"
    for record in sampled:
        data = by_family[record.family]
        try:
            with PageOpener(data) as opener:
                status, failure = guard_record(opener, record)
        except (FileNotFoundError, RuntimeError, ValueError):
            status, failure = FRAME_FAILED, FAIL_SOURCE_MISSING
        guard[record.sample_id] = (status, failure)
        counters = frame_by_signal[record.signal]
        counters["sampled"] += 1
        if record.boxes_by_page:
            counters["with_source_box"] += 1
        counters[status] += 1
        if failure:
            counters[f"class.{failure}"] += 1

    for signal in sorted(frame_by_signal):
        counters = frame_by_signal[signal]
        failed = int(counters.get(FRAME_FAILED, 0))
        # Everything that carried a page (a box crop or a page overview) went
        # through the guard; only a finding with no page at all did not.
        guarded = int(counters.get("sampled", 0)) - int(counters.get(NOT_RENDERABLE, 0))
        if guarded and failed > FRAME_FAILURE_LIMIT * guarded:
            counters["rule_stopped"] += 1

    images_by_signal: Counter = Counter()
    index_records: list[dict[str, Any]] = []
    draw = renderer or render_record
    for record in sampled:
        status, failure = guard[record.sample_id]
        stopped = bool(frame_by_signal[record.signal].get("rule_stopped", 0))
        record.status = status
        record.status_class = failure
        if status in (FRAME_OK, PAGE_OVERVIEW) and not stopped:
            data = by_family[record.family]
            try:
                with PageOpener(data) as opener:
                    images, render_status, render_failure = draw(
                        opener, record, images_dir
                    )
            except (FileNotFoundError, RuntimeError, ValueError):
                images, render_status, render_failure = (
                    [],
                    FRAME_FAILED,
                    FAIL_SOURCE_MISSING,
                )
            if render_status != status:
                record.status = render_status
                record.status_class = render_failure
            record.images = images
        counters = frame_by_signal[record.signal]
        if record.status != status:
            # A render-time failure moves the finding between guard buckets.
            counters[status] -= 1
            counters[record.status] += 1
            if failure:
                counters[f"class.{failure}"] -= 1
            if record.status_class:
                counters[f"class.{record.status_class}"] += 1
        images_by_signal[record.signal] += len(record.images)
        data = by_family[record.family]
        index_records.append(
            {
                "sample_id": record.sample_id,
                "signal": record.signal,
                "family": record.family,
                "severity": record.severity,
                "review_status": record.review_status,
                "status": record.status,
                "status_class": record.status_class,
                "rule_stopped": stopped,
                "images": [Path(path).name for path in record.images],
                "evidence_pages": [
                    {
                        "rel_path": data.page_locations.get(page, ("", -1))[0],
                        "page_index": data.page_locations.get(page, ("", -1))[1],
                    }
                    for page in record.crop_pages()
                ],
                "evidence_box_count": sum(
                    len(items) for items in record.boxes_by_page.values()
                ),
                "finding_fingerprint": record.key,
            }
        )

    payload = _public_payload(
        families,
        sampled,
        strata,
        {signal: dict(values) for signal, values in frame_by_signal.items()},
        images_by_signal,
    )
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)
    _write(
        Path(temp_root) / "index.json",
        {
            "phase": PHASE,
            "generated_at": payload["generated_at"],
            "note": (
                "PRIVATE: page locators, boxes, identifiers and the findings' own "
                "stored text. Never copy into the repository or a report."
            ),
            "samples": index_records,
        },
    )
    return payload


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    parser_samples = sub.add_parser("samples")
    parser_samples.add_argument("--inventory", required=True)
    parser_samples.add_argument("--temp-root", required=True)
    parser_samples.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "samples":
        payload = samples(Path(args.inventory), Path(args.temp_root), Path(args.out))
        print(
            json.dumps(
                {
                    "totals": payload["census"]["totals"],
                    "sampled": payload["sampled"],
                    "frame": {
                        signal: {
                            "sampled": values["sampled"],
                            "frame_ok": values["frame_ok"],
                            "frame_failed": values["frame_failed"],
                            "page_overview": values["page_overview"],
                            "not_renderable": values["not_renderable"],
                            "images": values["images"],
                            "rule_stopped": values["rule_stopped"],
                        }
                        for signal, values in payload["frame"].items()
                    },
                    "images": payload["images"]["total"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
