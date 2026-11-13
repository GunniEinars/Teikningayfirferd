"""EV-0B printed-identity census: counts only, never drawing text.

The EV-0B phase needs to know, per real family and per printed-identity class,
how many distinct printed identities occur on one sheet, on two or more sheets,
and how many of the multi-sheet identities are *comparable in principle* (a
printed value is present on at least two of those sheets). It also records how
many of those identities are already covered by the current comparison/finding
projection, and why the remainder is not covered.

Privacy: this module returns counts, class names and the engine's own machine
reason codes. It reads drawing text (native spans, annotation evidence, level
markers) in memory to classify and count, but it never returns, prints or stores
drawing text, drawing numbers, titles, project/client names or file names. The
only identifiers written to ``census.json`` are counts and reason codes.

It is a snapshot measurement tool, not production code. It opens every family
database strictly read-only (``file:...?mode=ro`` + ``PRAGMA query_only``) and
performs no writes, no OCR, no provider call and no network access. Where the
engine already has a read-only detector for a class (levels, opening schedules,
foundation pads) the tool reuses it instead of re-implementing its rules.

Usage:
    python snapshots/ev0/tools/identity_census.py \
        --inventory snapshots/ev0/inventory.json \
        --out snapshots/ev0/census.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine.storage import Database  # noqa: E402

CENSUS_VERSION = "1.0.0"
DB_FILENAME = "bim_review.sqlite3"

#: The engine's persisted "admitted" chain statuses (bim_engine.constants).
_ADMITTED_CHAIN_STATUSES = frozenset(
    {"validated", "validated_coordinate_approximate"}
)

#: A small, explicit printed-property vocabulary. The phase asks for a bounded
#: vocabulary, not a general NLP parser. Every pattern is anchored on a printed
#: engineering notation that the engine already treats as a property family.
PROPERTY_VOCABULARY: dict[str, re.Pattern[str]] = {
    # C30/37, C35/45
    "concrete_class": re.compile(r"\bC\s?\d{2}\s?/\s?\d{2}\b"),
    # S235/S275/S355/S420/S460 with an optional delivery class.
    "steel_grade": re.compile(r"\bS(?:235|275|355|420|460)(?:JR|J0|J2|K2)?\b"),
    # EI60, EI120, REI60, REI120
    "fire_rating": re.compile(r"\b(?:REI|EI)\s?\d{2,3}\b"),
    # "Steypuhulur: 40 mm" / "concrete cover 40 mm"
    "concrete_cover": re.compile(
        r"(?:steypuhul\w*|concrete\s+cover)\D{0,24}?(\d{2,3})\s*mm", re.IGNORECASE
    ),
    # "Einangrun: 100 mm" / "insulation 100 mm"
    "insulation_thickness": re.compile(
        r"(?:einangrun\w*|insulation)\D{0,24}?(\d{2,3})\s*mm", re.IGNORECASE
    ),
}

#: Properties whose printed value the engine already compares today (the
#: project-property pass). Used for coverage matching only.
_ENGINE_COMPARED_PROPERTIES = frozenset({"level", "concrete_cover"})


# ---------------------------------------------------------------------------
# small helpers (no drawing text leaves this module)
# ---------------------------------------------------------------------------


def normalise_token(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).upper()


def _json(value: Any) -> Any:
    if value in (None, ""):
        return None
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def open_readonly(db_path: str | Path) -> Database:
    """Open one family database strictly read-only (no migration, no write)."""

    return Database.open_readonly(db_path)


def _table_exists(db: Database, name: str) -> bool:
    try:
        return (
            db.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (name,),
            ).fetchone()
            is not None
        )
    except Exception:
        return False


def _latest_run_id(db: Database) -> str | None:
    row = db.conn.execute(
        "SELECT run_id FROM runs ORDER BY COALESCE(completed_at, started_at, created_at, '') "
        "DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row["run_id"]) if row is not None else None


def _latest_detection_id(db: Database, run_id: str) -> str | None:
    row = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row["detection_id"]) if row is not None else None


def _comparison_event(db: Database, run_id: str) -> Mapping[str, Any] | None:
    row = db.conn.execute(
        "SELECT detail FROM run_events WHERE run_id = ? "
        "AND kind = 'native_dimension_comparison' ORDER BY event_id DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    if row is None:
        return None
    payload = _json(row["detail"])
    return payload if isinstance(payload, Mapping) else None


def _current_comparison_run_id(
    db: Database, run_id: str, event: Mapping[str, Any] | None
) -> str | None:
    """The comparison container the review contract treats as current.

    The engine's own currentness rule is ''the latest V1 native comparison run,
    and only when its persisted pass report is completed''. This tool applies
    the same rule; it never counts a deferred/failed pass as coverage.
    """

    if event is not None:
        if str(event.get("status") or "") != "completed":
            return None
        visual_run_id = str(event.get("visual_run_id") or "").strip()
        if visual_run_id:
            return visual_run_id
    row = db.conn.execute(
        "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
        "AND phase = 'v1_native_dimension_comparison' "
        "ORDER BY started_at, visual_run_id LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row["visual_run_id"]) if row is not None else None


def _current_comparisons(db: Database, run_id: str, visual_run_id: str | None) -> list[Any]:
    if not visual_run_id:
        return []
    return db.conn.execute(
        "SELECT comparison_kind, outcome, comparison_state, "
        "deterministic_json AS element_identifier_json "
        "FROM visual_comparisons WHERE run_id = ? AND visual_run_id = ? "
        "ORDER BY comparison_id",
        (run_id, visual_run_id),
    ).fetchall()


def _current_findings(db: Database, run_id: str) -> list[Any]:
    latest = _latest_detection_id(db, run_id)
    if not latest:
        return []
    return db.conn.execute(
        "SELECT rule_id, source_identifier, target_identifiers_json, comparison_json "
        "FROM findings WHERE run_id = ? AND last_seen_detection_id = ?",
        (run_id, latest),
    ).fetchall()


def _comparison_tokens(rows: Iterable[Any]) -> set[str]:
    tokens: set[str] = set()
    for row in rows:
        payload = _json(row["element_identifier_json"])
        if not isinstance(payload, Mapping):
            continue
        for key in ("element_identifier", "subject_key"):
            value = normalise_token(payload.get(key))
            if value:
                tokens.add(value)
        for side in ("source", "target"):
            anchor = payload.get(side)
            if isinstance(anchor, Mapping):
                value = normalise_token(anchor.get("element_identifier"))
                if value:
                    tokens.add(value)
    return tokens


def _finding_tokens(rows: Iterable[Any]) -> set[str]:
    tokens: set[str] = set()
    for row in rows:
        source = normalise_token(row["source_identifier"])
        if source:
            tokens.add(source)
        targets = _json(row["target_identifiers_json"])
        if isinstance(targets, list):
            for value in targets:
                token = normalise_token(value)
                if token:
                    tokens.add(token)
    return tokens


def _block(
    identity_pages: Mapping[str, set[str]],
    identity_values: Mapping[str, Mapping[str, set[Any]]] | None = None,
    *,
    covered: set[str] | None = None,
    completed_checks: int | None = None,
) -> dict[str, Any]:
    """Build one class block from identity -> sheets (and optional values)."""

    covered = covered or set()
    values = identity_values or {}
    single = multi = multi_value = 0
    covered_count = 0
    for identity, pages in identity_pages.items():
        if len(pages) <= 1:
            single += 1
            continue
        multi += 1
        if len(values.get(identity) or {}) >= 2:
            multi_value += 1
        if identity in covered:
            covered_count += 1
    occurrences = sum(len(pages) for pages in identity_pages.values())
    comparable = multi_value
    block = {
        "occurrences": occurrences,
        "distinct_identities": len(identity_pages),
        "single_sheet": single,
        "multiple_sheets": multi,
        "multiple_sheets_value_on_two": multi_value,
        "comparable_in_principle": comparable,
        "compared_today": covered_count,
        "remainder": max(0, comparable - covered_count),
    }
    if completed_checks is not None:
        block["completed_checks_today"] = completed_checks
    return block


def _merge_blocks(blocks: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    total: dict[str, Any] = {}
    for block in blocks:
        for key, value in block.items():
            if isinstance(value, bool):
                total[key] = total.get(key, False) or value
            elif isinstance(value, (int, float)):
                total[key] = total.get(key, 0) + int(value)
            elif isinstance(value, Mapping):
                numeric = all(
                    isinstance(item, (int, float)) and not isinstance(item, bool)
                    for item in value.values()
                )
                if numeric:
                    merged = Counter(total.get(key) or {})
                    merged.update(value)
                    total[key] = dict(merged)
                else:
                    existing = total.get(key)
                    if isinstance(existing, Mapping):
                        total[key] = _merge_blocks([existing, value])
                    else:
                        total[key] = _merge_blocks([value])
            elif isinstance(value, list):
                existing = total.setdefault(key, [])
                for item in value:
                    if item not in existing:
                        existing.append(item)
            elif isinstance(value, str):
                total.setdefault(key, value)
    return total


def _counts(counter: Mapping[str, int]) -> dict[str, int]:
    return {str(key): int(value) for key, value in sorted(counter.items()) if value}


# ---------------------------------------------------------------------------
# class censuses
# ---------------------------------------------------------------------------


def census_element_marks(
    db: Database, run_id: str, covered: set[str]
) -> dict[str, Any]:
    """Explicit printed element/component marks carried by persisted evidence.

    Sources: admitted ``dimension_chains.element_mark`` and the persisted
    ``mark_association`` payload of ``dimension_annotations`` (printed mark,
    member profile designation, leader-bound component designation). The
    identity is the engine's own ``subject_identifier`` (for example
    ``TYPELEVEL:<mark>``) so it matches the comparison records directly.
    """

    identity_pages: dict[str, set[str]] = defaultdict(set)
    identity_values: dict[str, dict[str, set[Any]]] = defaultdict(
        lambda: defaultdict(set)
    )
    stages: dict[str, set[str]] = defaultdict(set)
    withheld: Counter[str] = Counter()

    if _table_exists(db, "dimension_chains"):
        for row in db.conn.execute(
            "SELECT element_mark, page_uid, value, validation_status "
            "FROM dimension_chains WHERE run_id = ?",
            (run_id,),
        ).fetchall():
            mark = normalise_token(row["element_mark"])
            if not mark:
                continue
            status = str(row["validation_status"] or "")
            if status in _ADMITTED_CHAIN_STATUSES:
                identity = f"TYPELEVEL:{mark}"
                identity_pages[identity].add(str(row["page_uid"]))
                identity_values[identity][str(row["page_uid"])].add(
                    round(float(row["value"]), 6)
                )
            else:
                withheld[f"chain_validation_status_{status or 'missing'}"] += 1

    annotations = db.conn.execute(
        "SELECT page_uid, printed_value, status, evidence_json "
        "FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    for row in annotations:
        evidence = _json(row["evidence_json"])
        if not isinstance(evidence, Mapping):
            evidence = {}
        page_uid = str(row["page_uid"])
        value = row["printed_value"]
        association = evidence.get("mark_association")
        if (
            isinstance(association, Mapping)
            and str(association.get("status") or "") == "associated"
        ):
            identity = normalise_token(
                association.get("subject_identifier")
                or f"TYPELEVEL:{association.get('mark')}"
            )
            if identity:
                identity_pages[identity].add(page_uid)
                try:
                    identity_values[identity][page_uid].add(
                        round(float(value), 6)
                    )
                except (TypeError, ValueError):
                    pass
                subject = evidence.get("geometric_subject")
                if isinstance(subject, Mapping):
                    stages[identity].add(
                        str(subject.get("highest_stage") or "unknown")
                    )
                continue
        # Not an admitted element-mark subject: record the engine's persisted
        # refusal/withheld state. Values are engine status strings only.
        if isinstance(association, Mapping) and association.get("status"):
            withheld[f"mark_association_{association.get('status')}"] += 1
            continue
        leader = evidence.get("leader_component_refusal")
        if isinstance(leader, Mapping) and leader.get("status"):
            withheld[f"leader_component_refusal_{leader.get('status')}"] += 1
            continue
        profile = evidence.get("member_profile_refusal")
        if isinstance(profile, Mapping) and profile.get("status"):
            withheld[f"member_profile_refusal_{profile.get('status')}"] += 1
            continue
        if str(row["status"] or "") == "supported":
            withheld["supported_without_printed_mark"] += 1
        else:
            withheld[f"annotation_status_{row['status'] or 'unknown'}"] += 1

    block = _block(identity_pages, identity_values, covered=covered)
    block["withheld_observations_by_reason"] = _counts(withheld)
    remainder = Counter()
    for identity, pages in identity_pages.items():
        if len(pages) < 2 or identity in covered:
            continue
        stage = sorted(stages.get(identity) or {"no_persisted_geometric_subject"})
        remainder[f"highest_evidence_stage_{stage[-1]}"] += 1
    block["remainder_by_reason"] = _counts(remainder)
    return block


def census_schedule_marks(
    db: Database, run_id: str, covered_findings: set[str]
) -> dict[str, Any]:
    """Door/window schedule marks and foundation-pad type marks.

    Reuses the engine's read-only detectors. A schedule mark is comparable in
    principle when the schedule defines it and at least two sheets reference it;
    a foundation type mark when its type definition and at least two plan
    occurrences exist. Completed checks are the detectors' own counts; only
    differences persist as findings, so "compared today" is the current
    persisted finding count, stated separately from completed checks.
    """

    opening: dict[str, Any] = {}
    foundation: dict[str, Any] = {}
    try:
        from bim_engine.opening_schedule import detect_opening_schedule

        result = detect_opening_schedule(db, run_id)
        defined = {normalise_token(mark) for mark in result.defined_marks}
        pages_by_mark: dict[str, set[str]] = defaultdict(set)
        for token in result.occurrences:
            pages_by_mark[normalise_token(token.mark)].add(str(token.page_uid))
        comparable = {
            mark
            for mark, pages in pages_by_mark.items()
            if mark in defined and len(pages) >= 2
        }
        opening = {
            "schedule_pages": len(result.schedule_pages),
            "defined_marks": len(defined),
            "occurrence_marks": len(pages_by_mark),
            "occurrences": len(result.occurrences),
            "undefined_occurrences": len(result.undefined),
            "comparable_in_principle": len(comparable),
            "compared_today": len({m for m in comparable if m in covered_findings}),
            "completed_checks_today": int(result.completed_checks),
            "refusals": _counts(result.refused),
            "excluded_pages": len(result.excluded_pages),
        }
        opening["remainder"] = max(
            0,
            opening["comparable_in_principle"] - opening["compared_today"],
        )
    except Exception as exc:  # honest failure, never a silent zero
        opening = {"unavailable": type(exc).__name__}

    try:
        from bim_engine.foundation_pads import detect_foundation_pads

        pads = detect_foundation_pads(db, run_id)
        pages_by_mark = defaultdict(set)
        for occurrence in pads.occurrences:
            pages_by_mark[normalise_token(occurrence.mark)].add(
                str(occurrence.page_uid)
            )
        type_marks = {normalise_token(item.mark) for item in pads.types}
        comparable = {
            mark
            for mark, pages in pages_by_mark.items()
            if mark in type_marks and len(pages) >= 2
        }
        foundation = {
            "type_definitions": len(pads.types),
            "occurrences": len(pads.occurrences),
            "occurrence_marks": len(pages_by_mark),
            "comparable_in_principle": len(comparable),
            "compared_today": len(
                {m for m in comparable if m in covered_findings}
            ),
            "completed_checks_today": int(pads.completed_checks),
            "refusals": _counts(pads.refused),
        }
        foundation["remainder"] = max(
            0,
            foundation["comparable_in_principle"] - foundation["compared_today"],
        )
    except Exception as exc:
        foundation = {"unavailable": type(exc).__name__}

    return {"opening_schedule": opening, "foundation_pads": foundation}


def census_named_levels(
    db: Database, run_id: str, current_findings: list[Any]
) -> dict[str, Any]:
    """Printed ``GK`` level markers the level-consistency rule reads."""

    try:
        from bim_engine.level_consistency import detect_level_consistency

        result = detect_level_consistency(db, run_id)
    except Exception as exc:
        return {"unavailable": type(exc).__name__}

    identity_pages: dict[str, set[str]] = defaultdict(set)
    identity_values: dict[str, dict[str, set[Any]]] = defaultdict(
        lambda: defaultdict(set)
    )
    for page_set in result.page_sets:
        for marker in page_set.markers:
            identity = normalise_token(marker.text)
            if not identity:
                continue
            identity_pages[identity].add(str(marker.page_uid))
            identity_values[identity][str(marker.page_uid)].add(
                round(float(marker.value_mm), 3)
            )

    covered: set[str] = set()
    covered_values: set[float] = set()
    for row in current_findings:
        if str(row["rule_id"] or "") != "R-J6":
            continue
        payload = _json(row["comparison_json"])
        if not isinstance(payload, Mapping):
            continue
        for key in ("source_mm", "target_mm"):
            try:
                covered_values.add(round(float(payload.get(key)), 3))
            except (TypeError, ValueError):
                pass
    for identity, values in identity_values.items():
        if any(
            round(float(value), 3) in covered_values
            for page_values in values.values()
            for value in page_values
        ):
            covered.add(identity)

    block = _block(
        identity_pages,
        identity_values,
        covered=covered,
        completed_checks=len(result.comparisons),
    )
    withheld: Counter[str] = Counter()
    for _page, reasons in result.refused_by_page.items():
        for reason, count in reasons.items():
            withheld[str(reason)] += int(count)
    block["withheld_pages_by_reason"] = _counts(withheld)
    block["remainder_by_reason"] = _counts(
        Counter({"consistent_checks_not_persisted_per_identity": block["remainder"]})
        if block["remainder"]
        else Counter()
    )
    return block


def census_printed_properties(
    db: Database, run_id: str, current_comparisons: list[Any]
) -> dict[str, Any]:
    """Printed property statements matched by the explicit vocabulary.

    Identity = ``<property>:<normalised value>``. The printed value is part of a
    property statement, so every occurrence carries a value. Coverage counts
    only the properties the engine already compares (concrete cover); the other
    vocabulary families have no comparison path today.
    """

    identity_pages: dict[str, set[str]] = defaultdict(set)
    identity_values: dict[str, dict[str, set[Any]]] = defaultdict(
        lambda: defaultdict(set)
    )
    per_property: Counter[str] = Counter()
    per_sheet: dict[str, set[str]] = defaultdict(set)

    spans = db.conn.execute(
        "SELECT page_uid, text FROM text_spans "
        "WHERE page_uid IN (SELECT page_uid FROM run_pages WHERE run_id = ?)",
        (run_id,),
    ).fetchall()
    for row in spans:
        text = str(row["text"] or "")
        if not text:
            continue
        page_uid = str(row["page_uid"])
        for name, pattern in PROPERTY_VOCABULARY.items():
            for match in pattern.finditer(text):
                if name in ("concrete_cover", "insulation_thickness"):
                    raw = match.group(1)
                    identity = f"{name}:{int(raw)}"
                    value: Any = int(raw)
                else:
                    token = normalise_token(match.group(0)).replace(" ", "")
                    identity = f"{name}:{token}"
                    value = token
                identity_pages[identity].add(page_uid)
                identity_values[identity][page_uid].add(value)
                per_property[name] += 1
                per_sheet[name].add(page_uid)

    covered: set[str] = set()
    engine_property_map = {"concrete_cover": "concrete_cover", "level": "level"}
    compared_values: dict[str, set[float]] = defaultdict(set)
    for row in current_comparisons:
        payload = _json(row["element_identifier_json"])
        if not isinstance(payload, Mapping):
            continue
        prop = str(payload.get("property_name") or "")
        if prop not in engine_property_map:
            continue
        for side in ("source", "target"):
            anchor = payload.get(side)
            if not isinstance(anchor, Mapping):
                continue
            try:
                compared_values[prop].add(round(float(anchor.get("value")), 3))
            except (TypeError, ValueError):
                pass
    for identity in identity_pages:
        name, _, raw_value = identity.partition(":")
        if name not in _ENGINE_COMPARED_PROPERTIES:
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            continue
        if value in compared_values.get(name, set()):
            covered.add(identity)

    block = _block(identity_pages, identity_values, covered=covered)
    block["occurrences_by_property"] = _counts(per_property)
    block["sheets_by_property"] = {
        name: len(pages) for name, pages in sorted(per_sheet.items())
    }
    block["vocabulary"] = sorted(PROPERTY_VOCABULARY)
    comparable = {
        identity for identity, pages in identity_pages.items() if len(pages) >= 2
    }
    uncovered = comparable - covered
    remainder = Counter()
    for identity in uncovered:
        name = identity.partition(":")[0]
        if name in _ENGINE_COMPARED_PROPERTIES:
            remainder["comparable_property_not_matched_to_current_comparison"] += 1
        else:
            remainder["no_engine_comparison_path_for_property"] += 1
    block["remainder_by_reason"] = _counts(remainder)
    return block


def census_drawing_references(db: Database, run_id: str) -> dict[str, Any]:
    """Printed drawing references (callouts/body mentions) and resolution state."""

    if not _table_exists(db, "references"):
        return {"unavailable": "references_table_missing"}
    rows = db.conn.execute(
        'SELECT page_uid, normalized_identifier, reference_type, resolution_status '
        'FROM "references" WHERE run_id = ?',
        (run_id,),
    ).fetchall()
    identity_pages: dict[str, set[str]] = defaultdict(set)
    resolution: Counter[str] = Counter()
    types: Counter[str] = Counter()
    for row in rows:
        reference_type = str(row["reference_type"] or "")
        types[reference_type] += 1
        if reference_type == "title_block_identity":
            continue
        identity = normalise_token(row["normalized_identifier"])
        if not identity:
            continue
        identity_pages[identity].add(str(row["page_uid"]))
        resolution[str(row["resolution_status"] or "unknown")] += 1

    # A reference is comparable in principle when it is printed on >= 2 sheets
    # and at least one occurrence resolves to exactly one imported target. It
    # has no numeric value; correspondence here is navigation, not a dimension.
    resolved: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if str(row["reference_type"] or "") == "title_block_identity":
            continue
        identity = normalise_token(row["normalized_identifier"])
        if identity and str(row["resolution_status"] or "") == "resolved_unique":
            resolved[identity].add(str(row["page_uid"]))
    comparable = {
        identity
        for identity, pages in identity_pages.items()
        if len(pages) >= 2 and resolved.get(identity)
    }

    block = _block(identity_pages)
    block["comparable_in_principle"] = len(comparable)
    block["compared_today"] = 0  # navigation evidence; no comparison is written
    block["completed_checks_today"] = 0
    block["remainder"] = len(comparable)
    block["withheld_observations_by_reason"] = _counts(resolution)
    block["reference_types"] = _counts(types)
    block["remainder_by_reason"] = _counts(
        Counter({"navigation_only_no_comparison_writer": len(comparable)})
        if comparable
        else Counter()
    )
    return block


def census_grid_subjects(db: Database, run_id: str, covered: set[str]) -> dict[str, Any]:
    """Admitted grid-axis-span measurement subjects (extra class, see report).

    Not one of the six phase classes, but it is an admitted value-independent
    subject class in the engine and is already compared. It is reported as its
    own row so the synthesis does not misattribute it to element marks.
    """

    identity_pages: dict[str, set[str]] = defaultdict(set)
    identity_values: dict[str, dict[str, set[Any]]] = defaultdict(
        lambda: defaultdict(set)
    )
    for row in db.conn.execute(
        "SELECT page_uid, printed_value, evidence_json FROM dimension_annotations "
        "WHERE run_id = ? AND identity_scope = 'page_grid_axis_pair'",
        (run_id,),
    ).fetchall():
        evidence = _json(row["evidence_json"])
        subject = evidence.get("geometric_subject") if isinstance(evidence, Mapping) else None
        if not isinstance(subject, Mapping):
            continue
        if str(subject.get("highest_stage") or "") not in {"E", "F"}:
            continue
        semantic = subject.get("semantic_subject")
        if not isinstance(semantic, Mapping) or not bool(
            semantic.get("value_independent")
        ):
            continue
        identifier = normalise_token(semantic.get("identifier"))
        if not identifier:
            continue
        identity_pages[identifier].add(str(row["page_uid"]))
        identity_values[identifier][str(row["page_uid"])].add(
            round(float(row["printed_value"]), 6)
        )
    block = _block(identity_pages, identity_values, covered=covered)
    block["remainder_by_reason"] = _counts(
        Counter({"admitted_grid_axis_span_without_current_comparison": block["remainder"]})
        if block["remainder"]
        else Counter()
    )
    return block


# ---------------------------------------------------------------------------
# per-family census
# ---------------------------------------------------------------------------


def _comparison_reason_projection(event: Mapping[str, Any] | None) -> dict[str, Any]:
    """The engine's own persisted comparison refusal/gap vocabulary (counts)."""

    if not event:
        return {"status": "no_persisted_comparison_event"}
    wanted_scalars = (
        "status",
        "engineering_complete",
        "engineering_gap_reason",
        "pairs_considered",
        "pairs_admitted",
        "pairs_refused",
        "equal_comparisons",
        "different_comparisons",
        "incompatible_comparisons",
        "comparisons_inserted",
        "comparisons_deduplicated",
        "related_page_pairs",
        "related_page_pairs_without_subject",
        "cross_view_status",
        "cross_view_reason",
        "cross_view_pairs_considered",
        "cross_view_pairs_admitted",
        "cross_revision_status",
        "cross_revision_reason",
        "cross_revision_pairs_considered",
        "cross_revision_pairs_admitted",
        "duplicate_submission_status",
        "duplicate_submission_reason",
        "duplicate_submission_pairs_considered",
        "duplicate_submission_pairs_admitted",
        "grid_correspondence_status",
        "grid_correspondence_reason",
        "grid_correspondence_pairs_considered",
        "grid_correspondence_pairs_admitted",
        "project_property_status",
        "project_property_reason",
        "project_property_engineering_gap",
        "project_property_pairs_considered",
        "project_property_pairs_admitted",
        "view_reference_status",
        "view_reference_reason",
        "view_reference_subject_pairs_considered",
        "view_reference_subject_pairs_admitted",
    )
    out: dict[str, Any] = {
        key: event[key] for key in wanted_scalars if key in event
    }
    for key in (
        "refusal_counts",
        "related_page_pairs_without_subject_by_reason",
        "cross_view_refusal_counts",
        "cross_revision_refusal_counts",
        "duplicate_submission_refusal_counts",
        "duplicate_submission_screened_counts",
        "grid_correspondence_refusal_counts",
        "project_property_refusal_counts",
        "view_reference_refusal_counts",
    ):
        value = event.get(key)
        if isinstance(value, Mapping):
            out[key] = _counts(value)
    return out


def census_family(
    family: Mapping[str, Any],
    *,
    run_id: str | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Census one indexed family from its read-only disposable database."""

    if db_path is None:
        root = family.get("data_root")
        if not root:
            raise ValueError(f"family {family.get('family')!r} has no data_root")
        db_path = Path(root) / DB_FILENAME
    db = open_readonly(db_path)
    try:
        run_id = run_id or family.get("run_id") or _latest_run_id(db)
        if not run_id:
            raise ValueError(f"family {family.get('family')!r} has no run")
        event = _comparison_event(db, run_id)
        current_run_id = _current_comparison_run_id(db, run_id, event)
        comparisons = _current_comparisons(db, run_id, current_run_id)
        findings = _current_findings(db, run_id)
        covered = _comparison_tokens(comparisons) | _finding_tokens(findings)

        classes = {
            "element_mark": census_element_marks(db, run_id, covered),
            "schedule_table_mark": census_schedule_marks(db, run_id, covered),
            "named_level": census_named_levels(db, run_id, findings),
            "printed_property_statement": census_printed_properties(
                db, run_id, comparisons
            ),
            "drawing_reference": census_drawing_references(db, run_id),
            "grid_axis_span_subject": census_grid_subjects(db, run_id, covered),
        }
        register_like = int((family.get("pdf") or {}).get("register_like_pages") or 0)
        table_like = int((family.get("pdf") or {}).get("table_like_pages") or 0)
        classes["register_entry"] = {
            "status": "none_found" if register_like == 0 else "candidate_pages",
            "register_like_pages": register_like,
            "table_like_candidate_pages": table_like,
            "single_sheet": 0,
            "multiple_sheets": 0,
            "comparable_in_principle": 0,
            "compared_today": 0,
            "remainder": 0,
        }
        return {
            "family": family.get("family"),
            "kind": family.get("kind"),
            "run_id": str(run_id),
            "native_pages": int((family.get("pdf") or {}).get("native_pages") or 0),
            "current_comparison_run": current_run_id,
            "current_comparison_records": len(comparisons),
            "current_findings": len(findings),
            "current_findings_by_rule": _counts(
                Counter(str(row["rule_id"] or "") for row in findings)
            ),
            "classes": classes,
            "comparison_reasons": _comparison_reason_projection(event),
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# inventory assembly
# ---------------------------------------------------------------------------


def build_census(
    inventory_path: str | Path,
    *,
    out_path: str | Path | None = None,
    family_filter: Iterable[str] | None = None,
) -> dict[str, Any]:
    inventory = json.loads(Path(inventory_path).read_text(encoding="utf-8"))
    families = inventory.get("families") or []
    wanted = set(family_filter or ())
    rows: list[dict[str, Any]] = []
    raster_only: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for family in families:
        code = str(family.get("family") or "")
        if wanted and code not in wanted:
            continue
        native_pages = int((family.get("pdf") or {}).get("native_pages") or 0)
        indexed = bool(family.get("indexed"))
        data_root = family.get("data_root")
        if not indexed or not data_root:
            skipped.append(
                {
                    "family": code,
                    "reason": str(family.get("reason") or "not_indexed"),
                    "native_pages": native_pages,
                }
            )
            continue
        if native_pages <= 0:
            raster_only.append(
                {
                    "family": code,
                    "native_pages": native_pages,
                    "status": "raster_only: not censusable natively",
                }
            )
            continue
        try:
            rows.append(census_family(family))
        except Exception as exc:
            rows.append(
                {
                    "family": code,
                    "error_class": type(exc).__name__,
                    "classes": {},
                }
            )

    totals: dict[str, Any] = {}
    class_names = sorted(
        {
            name
            for row in rows
            for name in (row.get("classes") or {})
        }
    )
    for name in class_names:
        blocks = [
            (row.get("classes") or {}).get(name)
            for row in rows
            if isinstance((row.get("classes") or {}).get(name), Mapping)
        ]
        totals[name] = _merge_blocks(block for block in blocks if block)
    totals["current_comparison_records"] = sum(
        int(row.get("current_comparison_records") or 0) for row in rows
    )
    totals["current_findings"] = sum(
        int(row.get("current_findings") or 0) for row in rows
    )

    census = {
        "phase": "EV-0B",
        "census_version": CENSUS_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": (
            "Counts, class names and engine reason codes only. No drawing text, "
            "drawing number, title, project/client name or file name is stored. "
            "Families with zero native pages are excluded from per-class counts "
            "and listed once as raster_only."
        ),
        "definitions": {
            "censusable": (
                "indexed families with native_pages > 0; raster-only families "
                "are excluded and not reported as zeros"
            ),
            "single_sheet": "distinct printed identities occurring on exactly one sheet",
            "multiple_sheets": "distinct printed identities occurring on >= 2 sheets",
            "comparable_in_principle": (
                "multi-sheet identity with a printed value present on >= 2 of "
                "those sheets (class-specific definition recorded per class)"
            ),
            "compared_today": (
                "comparable identity covered by a CURRENT comparison or finding: "
                "the latest V1 native comparison container when its persisted "
                "pass report is completed, and findings whose last_seen_detection_id "
                "is the latest detection pass"
            ),
            "withheld_reasons": (
                "the engine's own persisted status/reason codes; no new category "
                "is invented here"
            ),
        },
        "property_vocabulary": {
            name: pattern.pattern for name, pattern in PROPERTY_VOCABULARY.items()
        },
        "families": rows,
        "raster_only_families": raster_only,
        "skipped_families": skipped,
        "totals": totals,
    }
    if out_path is not None:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(
            json.dumps(census, indent=2, sort_keys=False, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return census


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inventory",
        default=str(REPO_ROOT / "snapshots" / "ev0" / "inventory.json"),
    )
    parser.add_argument(
        "--out",
        default=str(REPO_ROOT / "snapshots" / "ev0" / "census.json"),
    )
    parser.add_argument(
        "--family",
        action="append",
        dest="families",
        default=None,
        help="census only this family code (repeatable)",
    )
    args = parser.parse_args(argv)
    census = build_census(
        args.inventory, out_path=args.out, family_filter=args.families
    )
    print(
        json.dumps(
            {
                "out": str(args.out),
                "families": len(census["families"]),
                "raster_only": len(census["raster_only_families"]),
                "class_totals": {
                    name: values.get("comparable_in_principle")
                    for name, values in census["totals"].items()
                    if isinstance(values, Mapping)
                    and "comparable_in_principle" in values
                },
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
