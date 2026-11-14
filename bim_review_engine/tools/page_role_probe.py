"""EV-9D-M: how much do text documents (registers, specification books) cost?

Read-only DEV measurement over the data roots named in a map TSV (the EV-9B
dev map). It answers four questions without changing anything:

* what the production title rule (``classify_page_role``) currently decides;
* what the text pages it calls drawings own (annotation rows, findings) and
  whether they count in the ``analysis_coverage`` drawing-page numerator;
* whether page-structure signals persisted in the ``pages`` row separate text
  documents from drawings (thresholds are chosen from the dev separation and
  are therefore fitted to dev);
* a whole-population census of the candidate rule's effect, per family.

Every database is opened read-only (``mode=ro``). The tool refuses a ``data_dir``
that the map it was given does not name. It writes a per-page TSV (under a
temporary directory) and an aggregate JSON file; standard output carries counts
only. No drawing number, title, project name or file name is ever printed.

Dev is regression data: nothing measured here is evidence of generalisation.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict

if __package__ in (None, ""):  # pragma: no cover - direct script execution
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bim_engine.dimension_annotations import classify_page_role  # noqa: E402

_DB_NAME = "bim_review.sqlite3"
_TEXT_TRUTH = frozenset({"no", "register"})
_NOT_APPLICABLE = "not_applicable"

_PAGE_COLUMNS = (
    "page_uid",
    "sha256",
    "page_index",
    "width_pt",
    "height_pt",
    "char_count",
    "text_block_count",
    "text_line_count",
    "span_count",
    "image_block_count",
)


def read_map(path: str) -> list[dict[str, str]]:
    """Read the map TSV and require the columns this measurement needs."""
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    required = {"sample_id", "family", "data_dir", "page_uid"}
    missing = required - set(rows[0].keys() if rows else [])
    if missing:
        raise SystemExit(f"map is missing columns: {sorted(missing)}")
    return rows


def read_labels(path: str) -> dict[str, str]:
    """Read the dev truth labels as ``sample_id -> truth_is_drawing``."""
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return {row["sample_id"]: row["truth_is_drawing"] for row in rows}


def allowed_dirs(rows: list[dict[str, str]]) -> set[str]:
    """The exact data directories a map names. Nothing else is ever opened."""
    return {os.path.normcase(os.path.abspath(row["data_dir"])) for row in rows}


def checked_dir(data_dir: str, allowed: set[str]) -> str:
    """Return the resolved directory when the map names it, else ``SystemExit``."""
    resolved = os.path.normcase(os.path.abspath(data_dir))
    if resolved not in allowed:
        raise SystemExit("refusing a data directory that is not in the map")
    return resolved


def _connect(data_dir: str) -> sqlite3.Connection:
    """Open the run database read-only; ``SystemExit`` when it is absent."""
    database = os.path.join(data_dir, _DB_NAME)
    if not os.path.isfile(database):
        raise SystemExit("database not found in the mapped data directory")
    uri = "file:" + database.replace("\\", "/") + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _latest_run(connection: sqlite3.Connection, page_uid: str) -> str | None:
    """The latest run that owns the page, or ``None`` (missing table is empty)."""
    try:
        row = connection.execute(
            "SELECT di.run_id AS run_id FROM drawing_identities di "
            "LEFT JOIN runs r ON r.run_id = di.run_id "
            "WHERE di.page_uid = ? "
            "ORDER BY COALESCE(r.created_at, '') DESC, di.run_id DESC LIMIT 1",
            (page_uid,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    return row["run_id"] if row is not None else None


def _count(connection: sqlite3.Connection, sql: str, params: tuple) -> int:
    try:
        row = connection.execute(sql, params).fetchone()
    except sqlite3.OperationalError:
        return 0
    return int(row[0] or 0) if row is not None else 0


def _applicability(connection: sqlite3.Connection) -> dict[str, str]:
    """Per-page identity applicability/status from the run completeness rows."""
    result: dict[str, str] = {}
    try:
        rows = connection.execute(
            "SELECT page_uid, identity_applicability, identity_status "
            "FROM analysis_run_completeness"
        ).fetchall()
    except sqlite3.OperationalError:
        return result
    for row in rows:
        applicability = str(row["identity_applicability"] or "")
        status = str(row["identity_status"] or "")
        result[str(row["page_uid"])] = (
            _NOT_APPLICABLE
            if _NOT_APPLICABLE in (applicability, status)
            else (applicability or status)
        )
    return result


def _page_findings(connection: sqlite3.Connection) -> dict[str, set[str]]:
    """Distinct findings citing each page (link and evidence rows)."""
    result: dict[str, set[str]] = defaultdict(set)
    for table in ("finding_drawings", "finding_evidence"):
        try:
            rows = connection.execute(
                f"SELECT finding_id, page_uid FROM {table} "
                "WHERE page_uid IS NOT NULL"
            ).fetchall()
        except sqlite3.OperationalError:
            continue
        for row in rows:
            result[str(row["page_uid"])].add(str(row["finding_id"]))
    return result


def _run_findings(connection: sqlite3.Connection) -> dict[str, str]:
    """finding_id -> rule_id (missing table is empty)."""
    try:
        rows = connection.execute("SELECT finding_id, rule_id FROM findings").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {str(row["finding_id"]): str(row["rule_id"]) for row in rows}


def _signature(feature: dict[str, object]) -> tuple[int, int, int, int]:
    """A coarse persisted-layout signature used for same-file similarity."""
    return (
        int(feature["char_count"] or 0) // 200,
        int(feature["text_line_count"] or 0) // 20,
        int(feature["span_count"] or 0) // 20,
        int(feature["image_block_count"] or 0) // 5,
    )



def collect_pages(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    """One feature record per persisted page of every mapped root."""
    allowed = allowed_dirs(rows)
    families: dict[str, set[str]] = {}
    directories: dict[str, str] = {}
    for row in rows:
        resolved = checked_dir(row["data_dir"], allowed)
        directories.setdefault(resolved, row["data_dir"])
        families.setdefault(resolved, set()).add(row["family"])

    pages: list[dict[str, object]] = []
    for resolved in sorted(directories):
        connection = _connect(directories[resolved])
        family = "+".join(sorted(families[resolved]))
        applicability = _applicability(connection)
        findings_by_page = _page_findings(connection)
        rule_by_finding = _run_findings(connection)
        page_rows = connection.execute(
            f"SELECT {', '.join(_PAGE_COLUMNS)} FROM pages "
            "ORDER BY sha256, page_index, page_uid"
        ).fetchall()
        identity_cache: dict[str, sqlite3.Row | None] = {}

        def identity_row(page_uid: str) -> sqlite3.Row | None:
            if page_uid not in identity_cache:
                run_id = _latest_run(connection, page_uid)
                row = None
                if run_id is not None:
                    try:
                        row = connection.execute(
                            "SELECT drawing_title FROM drawing_identities "
                            "WHERE page_uid = ? AND run_id = ? LIMIT 1",
                            (page_uid, run_id),
                        ).fetchone()
                    except sqlite3.OperationalError:
                        row = None
                identity_cache[page_uid] = row
            return identity_cache[page_uid]

        for page_row in page_rows:
            uid = str(page_row["page_uid"])
            run_id = _latest_run(connection, uid)
            identity = identity_row(uid)
            title = str(identity["drawing_title"] or "") if identity is not None else ""
            annotation_rows = (
                _count(
                    connection,
                    "SELECT COUNT(*) FROM dimension_annotations "
                    "WHERE page_uid = ? AND run_id = ?",
                    (uid, run_id),
                )
                if run_id is not None
                else 0
            )
            eligible_rows = (
                _count(
                    connection,
                    "SELECT COUNT(*) FROM dimension_annotations "
                    "WHERE page_uid = ? AND run_id = ? AND comparison_eligible = 1",
                    (uid, run_id),
                )
                if run_id is not None
                else 0
            )
            candidate_rows = (
                _count(
                    connection,
                    "SELECT COUNT(*) FROM dimension_candidates "
                    "WHERE page_uid = ? AND run_id = ?",
                    (uid, run_id),
                )
                if run_id is not None
                else 0
            )
            findings = findings_by_page.get(uid, set())
            state = applicability.get(uid, "")
            char_count = int(page_row["char_count"] or 0)
            line_count = int(page_row["text_line_count"] or 0)
            block_count = int(page_row["text_block_count"] or 0)
            span_count = int(page_row["span_count"] or 0)
            pages.append(
                {
                    "family": family,
                    "page_uid": uid,
                    "sha256": str(page_row["sha256"] or ""),
                    "page_index": int(page_row["page_index"] or 0),
                    "role": classify_page_role(title),
                    "title_present": bool(" ".join(title.split())),
                    "identity_applicable": state != _NOT_APPLICABLE,
                    "char_count": char_count,
                    "text_line_count": line_count,
                    "text_block_count": block_count,
                    "span_count": span_count,
                    "image_block_count": int(page_row["image_block_count"] or 0),
                    "annotation_rows": annotation_rows,
                    "comparison_eligible_rows": eligible_rows,
                    "candidate_rows": candidate_rows,
                    "finding_ids": sorted(findings),
                    "rule_ids": sorted(
                        {rule_by_finding.get(fid, "") for fid in findings} - {""}
                    ),
                }
            )
        connection.close()

    # Same-file similarity: share of the file's pages with this page's signature.
    by_file: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for page in pages:
        by_file[(str(page["family"]), str(page["sha256"]))].append(page)
    for file_pages in by_file.values():
        counter = Counter(_signature(page) for page in file_pages)
        for page in file_pages:
            page["same_file_fraction"] = counter[_signature(page)] / len(file_pages)
    return pages


def _per_line(value: int, lines: int) -> float | None:
    return round(value / lines, 3) if lines else None


def _per_block(lines: int, blocks: int) -> float | None:
    return round(lines / blocks, 3) if blocks else None


def _stats(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    ordered = sorted(values)
    return {
        "min": round(ordered[0], 3),
        "p25": round(ordered[len(ordered) // 4], 3),
        "median": round(float(statistics.median(ordered)), 3),
        "p75": round(ordered[(3 * len(ordered)) // 4], 3),
        "max": round(ordered[-1], 3),
    }


def _thresholds(values: list[float]) -> list[float]:
    return sorted({round(value, 3) for value in values})



def _evaluate_signal(
    name: str,
    label: str,
    text_pages: list[dict[str, object]],
    drawing_pages: list[dict[str, object]],
    direction: str,
    value,
    *,
    structural: bool,
    note: str,
) -> dict[str, object]:
    """Pick one threshold per signal and report its confusion matrix.

    A 0-drawing-error threshold is preferred (safety direction). Only when no
    such threshold exists is the least-error threshold reported instead, with
    ``qualifies`` false. The threshold is chosen from the dev separation itself
    (all observed values), so it is fitted to dev and is not a generalisation
    claim.
    """
    candidates = _thresholds(
        [value(page) for page in text_pages + drawing_pages if value(page) is not None]
    )
    best: dict[str, object] | None = None
    for threshold in candidates:
        def predicate(page, threshold=threshold):
            observed = value(page)
            if observed is None:
                return False
            return observed >= threshold if direction == ">=" else observed <= threshold

        text_hits = [page for page in text_pages if predicate(page)]
        drawing_hits = [page for page in drawing_pages if predicate(page)]
        margin = None
        if text_hits:
            margin = round(
                min(value(page) for page in text_hits)  # type: ignore[type-var]
                - max(
                    (value(page) for page in drawing_pages if value(page) is not None),
                    default=0,
                ),
                3,
            )
        candidate = {
            "signal": name,
            "label": label,
            "direction": direction,
            "threshold": threshold,
            "text_captured": len(text_hits),
            "drawing_called_text": len(drawing_hits),
            "margin": margin,
            "structural": structural,
            "note": note,
        }
        key = (
            1 if not drawing_hits else 0,
            len(text_hits) - len(drawing_hits),
            len(text_hits),
            -len(drawing_hits),
            margin if margin is not None else -10**9,
            threshold,
        )
        if best is None or key > best["_key"]:  # type: ignore[operator]
            candidate["_key"] = key
            best = candidate
    if best is None:
        return {
            "signal": name,
            "label": label,
            "direction": direction,
            "threshold": None,
            "text_captured": 0,
            "drawing_called_text": 0,
            "margin": None,
            "structural": structural,
            "note": note + " (no observed threshold exists)",
        }
    best["qualifies"] = best["drawing_called_text"] == 0
    best.pop("_key", None)
    return best


def _signal_rules(
    text_pages: list[dict[str, object]], drawing_pages: list[dict[str, object]]
) -> dict[str, dict[str, object]]:
    """Every candidate signal the phase names, plus two direct page-density ones."""
    def chars_per_line(page):
        return _per_line(int(page["char_count"]), int(page["text_line_count"]))

    def lines_per_block(page):
        return _per_block(int(page["text_line_count"]), int(page["text_block_count"]))

    def lines(page):
        return float(int(page["text_line_count"]))

    def chars(page):
        return float(int(page["char_count"]))

    def spans(page):
        return float(int(page["span_count"]))

    def same_file(page):
        return round(float(page["same_file_fraction"]), 3)

    def zero_annotations_and_line_bound(page):
        return lines(page) if int(page["annotation_rows"]) == 0 else None

    def zero_annotations_and_cpl(page):
        if int(page["annotation_rows"]) != 0:
            return None
        return chars_per_line(page)

    def no_title_and_lines(page):
        return lines(page) if not page["title_present"] else None

    def annotation_count(page):
        return float(int(page["annotation_rows"]))

    rules = {
        "chars_per_line": _evaluate_signal(
            "chars_per_line",
            "characters per text line",
            text_pages,
            drawing_pages,
            ">=",
            chars_per_line,
            structural=True,
            note="prose lines carry many characters; dimension labels are short",
        ),
        "lines_per_block": _evaluate_signal(
            "lines_per_block",
            "text lines per text block",
            text_pages,
            drawing_pages,
            ">=",
            lines_per_block,
            structural=True,
            note="a prose/table block holds many lines; a drawing block holds a few labels",
        ),
        "lines_per_page": _evaluate_signal(
            "lines_per_page",
            "text lines per page",
            text_pages,
            drawing_pages,
            ">=",
            lines,
            structural=False,
            note="overlaps heavily between classes on dev",
        ),
        "char_count": _evaluate_signal(
            "char_count",
            "characters per page",
            text_pages,
            drawing_pages,
            ">=",
            chars,
            structural=False,
            note="a few drawing sheets carry more text than any dev text page",
        ),
        "span_count": _evaluate_signal(
            "span_count",
            "text spans per page",
            text_pages,
            drawing_pages,
            ">=",
            spans,
            structural=False,
            note="overlaps heavily between classes on dev",
        ),
        "same_file_fraction": _evaluate_signal(
            "same_file_fraction",
            "fraction of the file's pages sharing this page's layout signature",
            text_pages,
            drawing_pages,
            ">=",
            same_file,
            structural=True,
            note="a book of near-identical text pages; a drawing set varies page to page",
        ),
        "zero_annotations_and_lines": _evaluate_signal(
            "zero_annotations_and_lines",
            "no persisted dimension annotations and at least N text lines",
            text_pages,
            drawing_pages,
            ">=",
            zero_annotations_and_line_bound,
            structural=True,
            note="phase-requested signal: no annotation rows plus a line-count bound",
        ),
        "zero_annotations_and_chars_per_line": _evaluate_signal(
            "zero_annotations_and_chars_per_line",
            "no persisted dimension annotations and at least N characters per line",
            text_pages,
            drawing_pages,
            ">=",
            zero_annotations_and_cpl,
            structural=True,
            note="no annotation rows plus prose-length lines",
        ),
        "no_title_identity_and_lines": _evaluate_signal(
            "no_title_identity_and_lines",
            "no persisted drawing title and at least N text lines",
            text_pages,
            drawing_pages,
            ">=",
            no_title_and_lines,
            structural=False,
            note="most dev drawings also have no persisted title, so it does not separate",
        ),
        "annotation_count": _evaluate_signal(
            "annotation_count",
            "at most N persisted dimension annotations",
            text_pages,
            drawing_pages,
            "<=",
            annotation_count,
            structural=False,
            note="drawings with zero annotations are common; text registers can carry many",
        ),
    }
    rules["chars_per_line_or_lines_per_block"] = _evaluate_union(
        text_pages, drawing_pages
    )
    return rules


def _evaluate_union(
    text_pages: list[dict[str, object]], drawing_pages: list[dict[str, object]]
) -> dict[str, object]:
    """0-drawing-error union of the two structurally motivated density signals."""

    def cpl(page):
        return _per_line(int(page["char_count"]), int(page["text_line_count"]))

    def lpb(page):
        return _per_block(int(page["text_line_count"]), int(page["text_block_count"]))

    cpl_values = _thresholds([cpl(p) for p in text_pages + drawing_pages if cpl(p) is not None])
    lpb_values = _thresholds([lpb(p) for p in text_pages + drawing_pages if lpb(p) is not None])
    best: dict[str, object] | None = None
    for cpl_threshold in cpl_values:
        for lpb_threshold in lpb_values:
            def predicate(page, a=cpl_threshold, b=lpb_threshold):
                observed_cpl, observed_lpb = cpl(page), lpb(page)
                return (observed_cpl is not None and observed_cpl >= a) or (
                    observed_lpb is not None and observed_lpb >= b
                )

            text_hits = [page for page in text_pages if predicate(page)]
            drawing_hits = [page for page in drawing_pages if predicate(page)]
            candidate = {
                "signal": "chars_per_line_or_lines_per_block",
                "label": "prose-length lines or many lines per text block",
                "direction": ">=",
                "threshold": {"chars_per_line": cpl_threshold, "lines_per_block": lpb_threshold},
                "text_captured": len(text_hits),
                "drawing_called_text": len(drawing_hits),
                "margin": None,
                "structural": True,
                "note": "union of the two prose signals; thresholds fitted to dev",
            }
            key = (
                1 if not drawing_hits else 0,
                len(text_hits) - len(drawing_hits),
                len(text_hits),
                -len(drawing_hits),
                -(cpl_threshold + lpb_threshold),
            )
            if best is None or key > best["_key"]:  # type: ignore[operator]
                candidate["_key"] = key
                best = candidate
    if best is None:
        return {
            "signal": "chars_per_line_or_lines_per_block",
            "label": "prose-length lines or many lines per text block",
            "direction": ">=",
            "threshold": None,
            "text_captured": 0,
            "drawing_called_text": 0,
            "margin": None,
            "structural": True,
            "note": "no observed threshold combination exists",
        }
    best["qualifies"] = best["drawing_called_text"] == 0
    best.pop("_key", None)
    return best


def best_rule(rules: dict[str, dict[str, object]]) -> dict[str, object] | None:
    """The 0-drawing-error candidate capturing the most dev text pages."""
    qualifying = [
        rule
        for rule in rules.values()
        if rule.get("threshold") is not None
        and rule.get("drawing_called_text") == 0
        and int(rule.get("text_captured") or 0) > 0
    ]
    if not qualifying:
        return None

    def key(rule):
        margin = rule.get("margin")
        return (
            int(rule["text_captured"]),
            margin if margin is not None else -10**9,
            str(rule["signal"]),
        )

    return max(qualifying, key=key)


def _rule_predicate(rule: dict[str, object]):
    signal = str(rule["signal"])

    def cpl(page):
        return _per_line(int(page["char_count"]), int(page["text_line_count"]))

    def lpb(page):
        return _per_block(int(page["text_line_count"]), int(page["text_block_count"]))

    if signal == "chars_per_line_or_lines_per_block":
        thresholds = rule["threshold"]
        a = float(thresholds["chars_per_line"])  # type: ignore[index]
        b = float(thresholds["lines_per_block"])  # type: ignore[index]
        return lambda page: (cpl(page) is not None and cpl(page) >= a) or (
            lpb(page) is not None and lpb(page) >= b
        )
    if signal == "chars_per_line":
        t = float(rule["threshold"])
        return lambda page: cpl(page) is not None and cpl(page) >= t
    if signal == "lines_per_block":
        t = float(rule["threshold"])
        return lambda page: lpb(page) is not None and lpb(page) >= t
    if signal == "lines_per_page":
        t = float(rule["threshold"])
        return lambda page: float(int(page["text_line_count"])) >= t
    if signal == "char_count":
        t = float(rule["threshold"])
        return lambda page: float(int(page["char_count"])) >= t
    if signal == "span_count":
        t = float(rule["threshold"])
        return lambda page: float(int(page["span_count"])) >= t
    if signal == "same_file_fraction":
        t = float(rule["threshold"])
        return lambda page: float(page["same_file_fraction"]) >= t
    if signal == "zero_annotations_and_lines":
        t = float(rule["threshold"])
        return lambda page: int(page["annotation_rows"]) == 0 and float(
            int(page["text_line_count"])
        ) >= t
    if signal == "zero_annotations_and_chars_per_line":
        t = float(rule["threshold"])
        return lambda page: int(page["annotation_rows"]) == 0 and cpl(page) is not None and cpl(page) >= t
    if signal == "no_title_identity_and_lines":
        t = float(rule["threshold"])
        return lambda page: (not page["title_present"]) and float(
            int(page["text_line_count"])
        ) >= t
    if signal == "annotation_count":
        t = float(rule["threshold"])
        return lambda page: float(int(page["annotation_rows"])) <= t
    raise ValueError(f"unknown signal: {signal}")


def _sum_annotations(pages: list[dict[str, object]]) -> dict[str, int]:
    return {
        "pages": len(pages),
        "annotation_rows": sum(int(page["annotation_rows"]) for page in pages),
        "comparison_eligible_rows": sum(
            int(page["comparison_eligible_rows"]) for page in pages
        ),
        "candidate_rows": sum(int(page["candidate_rows"]) for page in pages),
        "findings": len({fid for page in pages for fid in page["finding_ids"]}),
    }


def measure(
    rows: list[dict[str, str]],
    labels: dict[str, str] | None,
    pages: list[dict[str, object]],
) -> dict[str, object]:
    """All required measurements as aggregate counts."""
    page_sample = {row["page_uid"]: row["sample_id"] for row in rows}
    page_uids = {str(page["page_uid"]) for page in pages}
    labelled_uids = {
        uid for uid in page_sample if labels is not None and uid in page_uids
    }
    text_pages = [
        page
        for page in pages
        if str(page["page_uid"]) in labelled_uids
        and labels.get(page_sample[str(page["page_uid"])]) in _TEXT_TRUTH
    ]
    drawing_pages = [
        page
        for page in pages
        if str(page["page_uid"]) in labelled_uids
        and labels.get(page_sample[str(page["page_uid"])]) not in _TEXT_TRUTH
    ]
    # Keep the map order for deterministic output.
    text_pages.sort(key=lambda page: str(page["page_uid"]))
    drawing_pages.sort(key=lambda page: str(page["page_uid"]))

    cross_tab = {
        "text_schedule_or_notes": sum(
            1 for page in text_pages if page["role"] == "schedule_or_notes"
        ),
        "text_drawing": sum(1 for page in text_pages if page["role"] == "drawing"),
        "drawing_schedule_or_notes": sum(
            1 for page in drawing_pages if page["role"] == "schedule_or_notes"
        ),
        "drawing_drawing": sum(1 for page in drawing_pages if page["role"] == "drawing"),
    }

    misclassified_text = [page for page in text_pages if page["role"] == "drawing"]
    coverage_counted = [
        page for page in misclassified_text if page["identity_applicable"]
    ]
    finding_rules: Counter[str] = Counter()
    for page in misclassified_text:
        for rule_id in page["rule_ids"]:
            finding_rules[str(rule_id)] += 1

    def signal_value(name: str):
        if name == "chars_per_line":
            return lambda page: _per_line(
                int(page["char_count"]), int(page["text_line_count"])
            )
        if name == "lines_per_block":
            return lambda page: _per_block(
                int(page["text_line_count"]), int(page["text_block_count"])
            )
        if name == "text_line_count":
            return lambda page: float(int(page["text_line_count"]))
        if name == "char_count":
            return lambda page: float(int(page["char_count"]))
        if name == "span_count":
            return lambda page: float(int(page["span_count"]))
        if name == "image_block_count":
            return lambda page: float(int(page["image_block_count"]))
        if name == "same_file_fraction":
            return lambda page: round(float(page["same_file_fraction"]), 3)
        if name == "annotation_rows":
            return lambda page: float(int(page["annotation_rows"]))
        raise KeyError(name)

    distributions = {}
    for name in (
        "chars_per_line",
        "lines_per_block",
        "text_line_count",
        "char_count",
        "span_count",
        "image_block_count",
        "same_file_fraction",
        "annotation_rows",
    ):
        getter = signal_value(name)
        distributions[name] = {
            "text": _stats(
                [value for page in text_pages if (value := getter(page)) is not None]
            ),
            "drawing": _stats(
                [value for page in drawing_pages if (value := getter(page)) is not None]
            ),
        }

    rules = _signal_rules(text_pages, drawing_pages)
    chosen = best_rule(rules)

    # Whole-population census (no labels needed).
    current_census: dict[str, Counter[str]] = defaultdict(Counter)
    candidate_census: dict[str, Counter[str]] = defaultdict(Counter)
    if chosen is not None:
        predicate = _rule_predicate(chosen)
    else:
        predicate = lambda page: False  # noqa: E731
    for page in pages:
        family = str(page["family"])
        current_census[family]["pages"] += 1
        candidate_census[family]["pages"] += 1
        if page["role"] == "schedule_or_notes":
            current_census[family]["called_text"] += 1
            current_census[family]["annotation_rows"] += int(page["annotation_rows"])
            current_census[family]["comparison_eligible_rows"] += int(
                page["comparison_eligible_rows"]
            )
            current_census[family]["findings"] += len(set(page["finding_ids"]))
        if predicate(page):
            candidate_census[family]["called_text"] += 1
            candidate_census[family]["annotation_rows"] += int(page["annotation_rows"])
            candidate_census[family]["comparison_eligible_rows"] += int(
                page["comparison_eligible_rows"]
            )
            candidate_census[family]["findings"] += len(set(page["finding_ids"]))
            if page["identity_applicable"]:
                candidate_census[family]["coverage_numerator_pages_removed"] += 1

    def _reduce(census: dict[str, Counter[str]]) -> dict[str, dict[str, int]]:
        return {
            family: {
                key: int(census[family][key])
                for key in (
                    "pages",
                    "called_text",
                    "annotation_rows",
                    "comparison_eligible_rows",
                    "findings",
                    "coverage_numerator_pages_removed",
                )
            }
            for family in sorted(census)
        }

    return {
        "phase": "EV-9D-M",
        "read_only": True,
        "dev_only": True,
        "roots": len({os.path.normcase(row["data_dir"]) for row in rows}),
        "pages_total": len(pages),
        "labelled_pages": len(text_pages) + len(drawing_pages),
        "text_pages": len(text_pages),
        "drawing_pages": len(drawing_pages),
        "current_rule": {
            "cross_tab": cross_tab,
            "text_pages_classed_drawing": len(misclassified_text),
            "text_pages_classed_schedule_or_notes": cross_tab[
                "text_schedule_or_notes"
            ],
        },
        "misclassified_text_cost": {
            **_sum_annotations(misclassified_text),
            "findings_by_rule": dict(sorted(finding_rules.items())),
            "coverage_numerator_pages": len(coverage_counted),
            "coverage_numerator_text_pages_not_applicable": len(misclassified_text)
            - len(coverage_counted),
        },
        "distributions": distributions,
        "signals": rules,
        "best_rule": chosen,
        "census": {
            "current_title_rule": _reduce(current_census),
            "candidate_rule": _reduce(candidate_census),
        },
    }



def write_pages(path: str, pages: list[dict[str, object]]) -> None:
    """Write the per-page detail (no title or identifier text) to a TSV."""
    columns = (
        "family",
        "page_uid",
        "page_index",
        "role",
        "title_present",
        "identity_applicable",
        "char_count",
        "text_line_count",
        "text_block_count",
        "span_count",
        "image_block_count",
        "chars_per_line",
        "lines_per_block",
        "same_file_fraction",
        "annotation_rows",
        "comparison_eligible_rows",
        "candidate_rows",
        "findings_citing",
    )
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(columns)
        for page in sorted(pages, key=lambda item: (str(item["family"]), str(item["page_uid"]))):
            writer.writerow(
                (
                    page["family"],
                    page["page_uid"],
                    page["page_index"],
                    page["role"],
                    int(bool(page["title_present"])),
                    int(bool(page["identity_applicable"])),
                    page["char_count"],
                    page["text_line_count"],
                    page["text_block_count"],
                    page["span_count"],
                    page["image_block_count"],
                    _per_line(int(page["char_count"]), int(page["text_line_count"])),
                    _per_block(int(page["text_line_count"]), int(page["text_block_count"])),
                    round(float(page["same_file_fraction"]), 3),
                    page["annotation_rows"],
                    page["comparison_eligible_rows"],
                    page["candidate_rows"],
                    len(set(page["finding_ids"])),
                )
            )


def main(argv: list[str] | None = None) -> int:
    """Run the measurement; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", required=True, help="dev map TSV naming the data roots")
    parser.add_argument("--labels", help="dev truth TSV (sample_id, truth_is_drawing)")
    parser.add_argument("--json-out", required=True, help="aggregate counts JSON")
    parser.add_argument("--pages-out", help="per-page TSV (no titles or identifiers)")
    args = parser.parse_args(argv)

    rows = read_map(args.map)
    labels = read_labels(args.labels) if args.labels else None
    pages = collect_pages(rows)
    result = measure(rows, labels, pages)
    with open(args.json_out, "w", encoding="utf-8", newline="") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1, sort_keys=True)
        handle.write("\n")
    if args.pages_out:
        write_pages(args.pages_out, pages)
    print(
        json.dumps(
            {
                "roots": result["roots"],
                "pages_total": result["pages_total"],
                "labelled_pages": result["labelled_pages"],
                "text_pages_classed_drawing": result["current_rule"][
                    "text_pages_classed_drawing"
                ],
                "best_rule": (
                    None
                    if result["best_rule"] is None
                    else {
                        "signal": result["best_rule"]["signal"],
                        "text_captured": result["best_rule"]["text_captured"],
                        "drawing_called_text": result["best_rule"][
                            "drawing_called_text"
                        ],
                    }
                ),
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())




