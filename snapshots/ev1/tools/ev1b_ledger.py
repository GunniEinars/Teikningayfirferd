"""EV-1B mutation ledger: choose printed values to mutate, counts only stdout.

The ledger itself contains drawing text and file names, so it is written only
under ``%TEMP%\\kilo\\ev1\\`` and is never read back into a report. This module
prints counts and class names only.

A mutation is ``detectable_in_principle`` when the same value-independent
identity (or chain/page structure) is printed with a value on another sheet, as
EV-0B's census established. Otherwise it is ``undetectable_by_design``: the
engine has no counterpart to compare it with. Both kinds are planted and kept
separate.

Usage:
    python snapshots/ev1/tools/ev1b_ledger.py build \
        --inventory snapshots/ev0/inventory.json \
        --out %TEMP%\\kilo\\ev1\\ledger.json \
        --summary %TEMP%\\kilo\\ev1\\ledger-summary.json \
        --per-family 24 --per-class 4

This is a snapshot measurement tool, not production code.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

DB_FILENAME = "bim_review.sqlite3"

CLASSES = (
    "element_mark_dimension",
    "named_level",
    "property_statement_value",
    "schedule_table_value",
    "chain_member",
    "unlabelled_dimension",
)

ADMITTED_CHAIN_STATUSES = {
    "admitted",
    "supported",
    "validated",
    "ok",
    "exact",
    "consistent",
}

_NUMERIC_TOKEN_RE = re.compile(r"[+\-]?\d+(?:[.,]\d+)?")
_DIMENSION_TOLERANCE = 0.02
_LEVEL_TOLERANCE_MM = 5.0

PROPERTY_VOCABULARY: dict[str, re.Pattern[str]] = {
    "concrete_class": re.compile(r"\bC\s?\d{2}\s?/\s?\d{2}\b"),
    "steel_grade": re.compile(r"\bS(?:235|275|355|420|460)(?:JR|J0|J2|K2)?\b"),
    "fire_rating": re.compile(r"\b(?:REI|EI)\s?\d{2,3}\b"),
    "concrete_cover": re.compile(
        r"(?:steypuhul\w*|concrete\s+cover)\D{0,24}?(\d{2,3})\s*mm",
        re.IGNORECASE,
    ),
    "insulation_thickness": re.compile(
        r"(?:einangrun\w*|insulation)\D{0,24}?(\d{2,3})\s*mm",
        re.IGNORECASE,
    ),
}


def _json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _vec4(value: Any) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    if box[2] <= box[0] or box[3] <= box[1]:
        return None
    return box


def _number_token(text: str) -> tuple[int, int, str] | None:
    match = None
    for candidate in _NUMERIC_TOKEN_RE.finditer(text or ""):
        match = candidate
    if match is None:
        return None
    return match.start(), match.end(), match.group(0)


def _replace_last_number(text: str, new_token: str) -> str | None:
    token = _number_token(text)
    if token is None:
        return None
    start, end, _old = token
    output = text[:start] + new_token + text[end:]
    return output if output != text else None


def _format_like(old: str, value: float) -> str | None:
    """Format ``value`` with the same decimal shape and sign as ``old``."""
    if not math.isfinite(value):
        return None
    sign = old.startswith("+") or old.startswith("-")
    body = old[1:] if sign else old
    decimals = 0
    if "." in body:
        decimals = len(body.split(".", 1)[1])
    elif "," in body:
        decimals = len(body.split(",", 1)[1])
    rendered = f"{value:.{decimals}f}"
    if sign and not rendered.startswith("-"):
        rendered = ("+" if old.startswith("+") else "") + rendered
    if rendered == old:
        return None
    return rendered


def _magnitude_variants(
    text: str,
    *,
    tolerance: float,
    inside: float,
    outside: float,
    two: bool = True,
) -> list[dict[str, Any]]:
    """Return inside/outside value variants (absolute deltas)."""
    token = _number_token(text or "")
    if token is None:
        return []
    start, end, raw = token
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return []
    if value <= 0:
        return []
    variants: list[dict[str, Any]] = []
    seen: set[str] = set()
    plans = []
    if two:
        plans.append(("inside", max(1.0, inside)))
        plans.append(("outside", max(2.0, outside)))
    else:
        plans.append(("outside", max(2.0, outside)))
    for relation, delta in plans:
        new_value = value + delta
        new_token = _format_like(raw, new_value)
        if not new_token or new_token in seen:
            continue
        new_text = text[:start] + new_token + text[end:]
        if new_text == text:
            continue
        seen.add(new_token)
        variants.append(
            {
                "magnitude": relation,
                "delta": round(delta, 4),
                "relative_delta": round(delta / value, 6),
                "tolerance": tolerance,
                "new_text": new_text,
            }
        )
    return variants


def _exact_variants(text: str, deltas: Sequence[float]) -> list[dict[str, Any]]:
    token = _number_token(text or "")
    if token is None:
        return []
    start, end, raw = token
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return []
    variants: list[dict[str, Any]] = []
    for index, delta in enumerate(deltas):
        new_token = _format_like(raw, value + delta)
        if not new_token:
            continue
        variants.append(
            {
                "magnitude": "inside" if index == 0 else "outside",
                "delta": delta,
                "relative_delta": round(delta / value, 6) if value else None,
                "tolerance": 0.0,
                "new_text": text[:start] + new_token + text[end:],
            }
        )
    return variants


def _exact_variants_at(
    text: str, start: int, end: int, deltas: Sequence[float]
) -> list[dict[str, Any]]:
    """Change the numeric token at ``text[start:end]`` by absolute deltas."""
    raw = text[start:end]
    if _number_token(raw) is None:
        return []
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return []
    variants: list[dict[str, Any]] = []
    for index, delta in enumerate(deltas):
        new_token = _format_like(raw, value + delta)
        if not new_token:
            continue
        variants.append(
            {
                "magnitude": "inside" if index == 0 else "outside",
                "delta": delta,
                "relative_delta": round(delta / value, 6) if value else None,
                "tolerance": 0.0,
                "new_text": text[:start] + new_token + text[end:],
            }
        )
    return variants


def _code_variants_at(text: str, start: int, end: int) -> list[dict[str, Any]]:
    """A plausible single-digit change for the coded value at ``start:end``."""
    raw = text[start:end]
    digits = [index for index, char in enumerate(raw) if char.isdigit()]
    if not digits:
        return []
    index = digits[-1]
    digit = str((int(raw[index]) + 1) % 10)
    new_raw = raw[:index] + digit + raw[index + 1 :]
    if new_raw == raw:
        return []
    return [
        {
            "magnitude": "single_digit",
            "delta": None,
            "relative_delta": None,
            "tolerance": 0.0,
            "new_text": text[:start] + new_raw + text[end:],
        }
    ]


@dataclass
class Candidate:
    family: str
    class_name: str
    page_uid: str
    rel_path: str
    page_index: int
    bbox: list[float]
    old_text: str
    identity: str
    identity_scope: str
    detectable_in_principle: bool
    detectability_reason: str
    variants: list[dict[str, Any]] = field(default_factory=list)
    source_kind: str = "annotation"
    extra: dict[str, Any] = field(default_factory=dict)

    def safe(self) -> dict[str, Any]:
        """Counts-only projection (never written to results)."""
        return {
            "class_name": self.class_name,
            "detectable_in_principle": self.detectable_in_principle,
            "detectability_reason": self.detectability_reason,
            "variant_count": len(self.variants),
            "source_kind": self.source_kind,
        }


def _page_rows(db: Any, run_id: str) -> list[dict[str, Any]]:
    rows = db.conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path "
        "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _page_index(page_rows: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    return {str(row["page_uid"]): row for row in page_rows}


def _annotation_rows(db: Any, run_id: str) -> list[Mapping[str, Any]]:
    return db.conn.execute(
        "SELECT da.annotation_key, da.page_uid, da.printed_text, da.printed_value, "
        "da.text_bbox_json, da.status, da.property_name, da.annotation_kind, "
        "da.comparison_eligible, da.reason, da.evidence_json, da.association_json, da.orientation "
        "FROM dimension_annotations da WHERE da.run_id = ?",
        (run_id,),
    ).fetchall()


def _annotation_class(evidence: Mapping[str, Any]) -> tuple[str, str, str]:
    """Return ``(class_name, identity, identity_scope)`` for an annotation."""
    association = evidence.get("mark_association")
    if isinstance(association, Mapping) and str(association.get("status") or "") == "associated":
        identity = str(
            association.get("subject_identifier")
            or f"TYPELEVEL:{association.get('mark') or ''}"
        ).strip()
        if identity:
            return "element_mark_dimension", identity, "engine_subject_identifier"
    leader = evidence.get("leader_component_association")
    if isinstance(leader, Mapping) and str(leader.get("status") or "") in {"associated", "admitted"}:
        identity = str(
            leader.get("component_instance_key")
            or leader.get("subject_identifier")
            or ""
        ).strip()
        if identity:
            return "element_mark_dimension", identity, "engine_component_identity"
    return "unlabelled_dimension", "", "no_printed_mark"


def _geometry_signature(page_uid: str, evidence: Mapping[str, Any]) -> str | None:
    line = evidence.get("dimension_line")
    boundaries = evidence.get("boundaries")
    span = evidence.get("span_pt")
    if line is None or span is None:
        return None
    try:
        line_value = round(float(line) * 2.0) / 2.0
        span_value = round(float(span) * 2.0) / 2.0
        ends = sorted(round(float(item) * 2.0) / 2.0 for item in (boundaries or []))
    except (TypeError, ValueError):
        return None
    if len(ends) != 2:
        return None
    return f"{line_value}:{ends[0]}:{ends[1]}:{span_value}"


def _collect_annotations(
    db: Any,
    run_id: str,
    page_index: Mapping[str, Mapping[str, Any]],
) -> tuple[list[Candidate], dict[str, set[str]], dict[str, set[str]]]:
    identity_pages: dict[str, set[str]] = defaultdict(set)
    geometry_pages: dict[str, set[str]] = defaultdict(set)
    prepared: list[dict[str, Any]] = []
    for row in _annotation_rows(db, run_id):
        text = str(row["printed_text"] or "").strip()
        if not text or _number_token(text) is None:
            continue
        bbox = _vec4(_json(row["text_bbox_json"]))
        page_uid = str(row["page_uid"])
        page = page_index.get(page_uid)
        if bbox is None or page is None:
            continue
        evidence = _json(row["evidence_json"])
        if not isinstance(evidence, Mapping):
            evidence = {}
        class_name, identity, scope = _annotation_class(evidence)
        if class_name == "element_mark_dimension":
            identity_pages[identity].add(page_uid)
        signature = _geometry_signature(page_uid, evidence)
        if signature:
            geometry_pages[signature].add(page_uid)
        association = _json(row["association_json"])
        footprint = None
        if isinstance(association, Mapping):
            footprint = _vec4(association.get("footprint"))
        footprint_key = None
        if footprint:
            footprint_key = (
                page_uid,
                tuple(round(float(value) * 2.0) / 2.0 for value in footprint),
                str(row["orientation"] or ""),
            )
        prepared.append(
            {
                "page_uid": page_uid,
                "rel_path": str(page["rel_path"]),
                "page_index": int(page["page_index"]),
                "bbox": bbox,
                "text": text,
                "class_name": class_name,
                "identity": identity,
                "scope": scope,
                "signature": signature,
                "footprint_key": footprint_key,
            }
        )

    candidates: list[Candidate] = []
    signature_page_counts: dict[tuple[str, str], int] = defaultdict(int)
    footprint_counts: dict[tuple[Any, ...], int] = defaultdict(int)
    for item in prepared:
        if item["signature"]:
            signature_page_counts[(item["signature"], item["page_uid"])] += 1
        if item["footprint_key"]:
            footprint_counts[item["footprint_key"]] += 1
    for item in prepared:
        same_page_duplicate = (
            bool(item["signature"])
            and signature_page_counts.get((item["signature"], item["page_uid"]), 0) > 1
        )
        same_footprint_duplicate = bool(item["footprint_key"]) and footprint_counts.get(
            item["footprint_key"], 0
        ) > 1
        if item["class_name"] == "element_mark_dimension":
            other_pages = identity_pages.get(item["identity"], set()) - {item["page_uid"]}
            detectable = bool(other_pages) or same_page_duplicate or same_footprint_duplicate
            if other_pages:
                reason = "same_subject_on_another_sheet"
            elif same_page_duplicate or same_footprint_duplicate:
                reason = "same_page_duplicate_extent_structure"
            else:
                reason = "subject_only_on_this_sheet"
        else:
            signature = item["signature"]
            other_pages = geometry_pages.get(signature, set()) - {item["page_uid"]} if signature else set()
            detectable = bool(other_pages) or same_page_duplicate or same_footprint_duplicate
            if other_pages:
                reason = "same_value_blind_geometry_on_another_sheet"
            elif same_page_duplicate or same_footprint_duplicate:
                reason = "same_page_duplicate_extent_structure"
            else:
                reason = "no_value_blind_geometry_counterpart"
        variants = _magnitude_variants(
            item["text"],
            tolerance=_DIMENSION_TOLERANCE,
            inside=max(1.0, _numeric_value(item["text"]) * _DIMENSION_TOLERANCE / 2.0),
            outside=max(2.0, _numeric_value(item["text"]) * _DIMENSION_TOLERANCE * 5.0),
        )
        if not variants:
            continue
        candidates.append(
            Candidate(
                family="",
                class_name=item["class_name"],
                page_uid=item["page_uid"],
                rel_path=item["rel_path"],
                page_index=item["page_index"],
                bbox=item["bbox"],
                old_text=item["text"],
                identity=item["identity"] or item["signature"] or "",
                identity_scope=item["scope"],
                detectable_in_principle=detectable,
                detectability_reason=reason,
                variants=variants,
            )
        )
    return candidates, identity_pages, geometry_pages


def _numeric_value(text: str) -> float:
    token = _number_token(text or "")
    if token is None:
        return 0.0
    try:
        return abs(float(token[2].replace(",", ".")))
    except ValueError:
        return 0.0


def _chain_text_bbox(
    db: Any, run_id: str, page_uid: str, text: str, text_line: Any
) -> list[float] | None:
    """Find the dimension text bbox for a chain's printed value."""
    try:
        anchor = float(text_line)
    except (TypeError, ValueError):
        anchor = None
    rows = db.conn.execute(
        "SELECT printed_text, text_bbox_json FROM dimension_annotations "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ).fetchall()
    best: tuple[float, list[float]] | None = None
    for row in rows:
        if str(row["printed_text"] or "").strip() != text:
            continue
        bbox = _vec4(_json(row["text_bbox_json"]))
        if bbox is None:
            continue
        center_y = (bbox[1] + bbox[3]) / 2.0
        distance = abs(center_y - anchor) if anchor is not None else 0.0
        if best is None or distance < best[0]:
            best = (distance, bbox)
    return best[1] if best else None


def _collect_chains(
    db: Any,
    run_id: str,
    page_index: Mapping[str, Mapping[str, Any]],
) -> list[Candidate]:
    try:
        rows = db.conn.execute(
            "SELECT chain_key, page_uid, element_mark, value, validation_status, "
            "tag_bbox_json, evidence_text, chain_json FROM dimension_chains WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
        return []
    chain_pages: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        mark = re.sub(r"\s+", "", str(row["element_mark"] or "")).upper()
        status = str(row["validation_status"] or "")
        if mark and status in ADMITTED_CHAIN_STATUSES:
            chain_pages[f"TYPELEVEL:{mark}"].add(str(row["page_uid"]))

    candidates: list[Candidate] = []
    for row in rows:
        mark = re.sub(r"\s+", "", str(row["element_mark"] or "")).upper()
        status = str(row["validation_status"] or "")
        if not mark or status not in ADMITTED_CHAIN_STATUSES:
            continue
        payload = _json(row["chain_json"])
        if not isinstance(payload, Mapping):
            payload = {}
        text = str(payload.get("text") or row["evidence_text"] or "").strip()
        page_uid = str(row["page_uid"])
        page = page_index.get(page_uid)
        bbox = _chain_text_bbox(db, run_id, page_uid, text, payload.get("text_line"))
        if bbox is None:
            bbox = _vec4(_json(row["tag_bbox_json"]))
        if not text or bbox is None or page is None or _number_token(text) is None:
            continue
        identity = f"TYPELEVEL:{mark}"
        other_pages = chain_pages.get(identity, set()) - {page_uid}
        value = _numeric_value(text)
        variants = _magnitude_variants(
            text,
            tolerance=_DIMENSION_TOLERANCE,
            inside=max(1.0, value * _DIMENSION_TOLERANCE / 2.0),
            outside=max(2.0, value * _DIMENSION_TOLERANCE * 5.0),
        )
        if not variants:
            continue
        candidates.append(
            Candidate(
                family="",
                class_name="chain_member",
                page_uid=page_uid,
                rel_path=str(page["rel_path"]),
                page_index=int(page["page_index"]),
                bbox=bbox,
                old_text=text,
                identity=identity,
                identity_scope="engine_element_mark",
                detectable_in_principle=bool(other_pages),
                detectability_reason=(
                    "same_chain_identity_on_another_sheet"
                    if other_pages
                    else "chain_identity_only_on_this_sheet"
                ),
                variants=variants,
                source_kind="dimension_chain",
            )
        )
    return candidates


def _collect_levels(db: Any, run_id: str, page_index: Mapping[str, Mapping[str, Any]]) -> list[Candidate]:
    try:
        from bim_engine.level_consistency import detect_level_consistency

        result = detect_level_consistency(db, run_id)
    except Exception:
        return []

    page_sets = list(result.page_sets)
    candidates: list[Candidate] = []
    for left in page_sets:
        markers = list(left.markers)
        if not markers:
            continue
        counterpart = False
        for right in page_sets:
            if right is left or len(right.markers) != len(markers):
                continue
            differences = [abs(a.value_mm - b.value_mm) for a, b in zip(markers, right.markers)]
            if len(differences) >= 2 and sum(1 for item in differences if item <= _LEVEL_TOLERANCE_MM) >= len(differences) - 1:
                counterpart = True
                break
        for rank, marker in enumerate(markers):
            page = page_index.get(marker.page_uid)
            if page is None:
                continue
            text = str(marker.text or "").strip()
            token = _number_token(text)
            if not text or token is None:
                continue
            metres = marker.value_mm / 1000.0
            variants = _magnitude_variants(
                text,
                tolerance=_LEVEL_TOLERANCE_MM / 1000.0,
                inside=0.002,
                outside=0.100,
            )
            if not variants:
                continue
            candidates.append(
                Candidate(
                    family="",
                    class_name="named_level",
                    page_uid=str(marker.page_uid),
                    rel_path=str(page["rel_path"]),
                    page_index=int(page["page_index"]),
                    bbox=[float(item) for item in marker.bbox],
                    old_text=text,
                    identity=f"LEVEL_RANK:{rank}",
                    identity_scope="rank_correlated_level",
                    detectable_in_principle=counterpart,
                    detectability_reason=(
                        "rank_aligned_level_set_on_another_sheet"
                        if counterpart
                        else "no_rank_aligned_level_set"
                    ),
                    variants=variants,
                    source_kind="level_marker",
                )
            )
    return candidates


def _collect_properties(
    db: Any,
    run_id: str,
    page_index: Mapping[str, Mapping[str, Any]],
) -> list[Candidate]:
    spans = db.conn.execute(
        "SELECT page_uid, text, x0, y0, x1, y1 FROM text_spans "
        "WHERE page_uid IN (SELECT page_uid FROM run_pages WHERE run_id = ?)",
        (run_id,),
    ).fetchall()
    identity_pages: dict[str, set[str]] = defaultdict(set)
    prepared: list[dict[str, Any]] = []
    for row in spans:
        text = str(row["text"] or "")
        if not text or len(text) > 48:
            continue
        page_uid = str(row["page_uid"])
        page = page_index.get(page_uid)
        if page is None:
            continue
        try:
            bbox = [float(row["x0"]), float(row["y0"]), float(row["x1"]), float(row["y1"])]
        except (TypeError, ValueError):
            continue
        if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            continue
        for name, pattern in PROPERTY_VOCABULARY.items():
            for match in pattern.finditer(text):
                if name in {"concrete_cover", "insulation_thickness"}:
                    raw = match.group(1)
                    token = _number_token(raw)
                    if token is None:
                        continue
                    value = str(int(raw))
                    identity = f"{name}:{value}"
                    variants = _exact_variants_at(
                        text, match.start(1), match.end(1), (1.0, 5.0)
                    )
                else:
                    raw = match.group(0)
                    token = _number_token(raw)
                    if token is None:
                        continue
                    identity = f"{name}:{re.sub(r'\s+', '', raw).upper()}"
                    variants = _code_variants_at(text, match.start(0), match.end(0))
                if not variants:
                    continue
                identity_pages[identity].add(page_uid)
                prepared.append(
                    {
                        "page_uid": page_uid,
                        "rel_path": str(page["rel_path"]),
                        "page_index": int(page["page_index"]),
                        "bbox": bbox,
                        "text": text,
                        "identity": identity,
                        "variants": variants,
                    }
                )

    candidates: list[Candidate] = []
    seen: set[tuple[str, str, str]] = set()
    for item in prepared:
        key = (item["page_uid"], item["identity"], item["text"])
        if key in seen:
            continue
        seen.add(key)
        other_pages = identity_pages.get(item["identity"], set()) - {item["page_uid"]}
        candidates.append(
            Candidate(
                family="",
                class_name="property_statement_value",
                page_uid=item["page_uid"],
                rel_path=item["rel_path"],
                page_index=item["page_index"],
                bbox=item["bbox"],
                old_text=item["text"],
                identity=item["identity"],
                identity_scope="printed_property_statement",
                detectable_in_principle=bool(other_pages),
                detectability_reason=(
                    "same_printed_property_on_another_sheet"
                    if other_pages
                    else "property_statement_only_on_this_sheet"
                ),
                variants=item["variants"],
                source_kind="text_span",
            )
        )
    return candidates


def _collect_schedule_values(
    db: Any,
    run_id: str,
    page_index: Mapping[str, Mapping[str, Any]],
) -> list[Candidate]:
    try:
        from bim_engine.opening_property_consistency import detect_opening_properties

        result = detect_opening_properties(db, run_id)
    except Exception:
        return []
    observations = list(result.observations)
    if not observations:
        return []
    by_identity: dict[str, set[str]] = defaultdict(set)
    for observation in observations:
        by_identity[f"{observation.mark}:{observation.property_kind}:{observation.basis}"].add(
            str(observation.page_uid)
        )
    span_cache: dict[str, list[Mapping[str, Any]]] = {}
    candidates: list[Candidate] = []
    seen: set[tuple[str, str]] = set()
    for observation in observations:
        page_uid = str(observation.page_uid)
        page = page_index.get(page_uid)
        text_bbox = list(observation.text_bbox or [])
        if page is None or len(text_bbox) != 4:
            continue
        if page_uid not in span_cache:
            span_cache[page_uid] = db.conn.execute(
                "SELECT text, x0, y0, x1, y1 FROM text_spans WHERE page_uid = ?",
                (page_uid,),
            ).fetchall()
        span_text = None
        span_bbox = None
        for span in span_cache[page_uid]:
            try:
                box = [float(span["x0"]), float(span["y0"]), float(span["x1"]), float(span["y1"])]
            except (TypeError, ValueError):
                continue
            if abs(box[0] - text_bbox[0]) <= 2 and abs(box[1] - text_bbox[1]) <= 2 and abs(box[2] - text_bbox[2]) <= 2 and abs(box[3] - text_bbox[3]) <= 2:
                span_text = str(span["text"] or "")
                span_bbox = box
                break
        if span_text is None or span_bbox is None or _number_token(span_text) is None:
            continue
        identity = f"{observation.mark}:{observation.property_kind}:{observation.basis}"
        key = (page_uid, identity + ":" + span_text)
        if key in seen:
            continue
        seen.add(key)
        other_pages = by_identity.get(identity, set()) - {page_uid}
        candidates.append(
            Candidate(
                family="",
                class_name="schedule_table_value",
                page_uid=page_uid,
                rel_path=str(page["rel_path"]),
                page_index=int(page["page_index"]),
                bbox=span_bbox,
                old_text=span_text,
                identity=identity,
                identity_scope="schedule_opening_property",
                detectable_in_principle=bool(other_pages),
                detectability_reason=(
                    "same_schedule_property_on_another_sheet"
                    if other_pages
                    else "same_basis_schedule_counterpart_absent"
                ),
                variants=_exact_variants(span_text, (10.0, 40.0)),
                source_kind="schedule_observation",
            )
        )
    return candidates


CLASS_PICK_CAP = {
    "schedule_table_value": 1,
    "unlabelled_dimension": 1,
}


def _spread_by_page(items: Sequence[Candidate], limit: int) -> list[Candidate]:
    """Take up to ``limit`` items, cycling over pages so one page cannot dominate."""
    groups: dict[int, list[Candidate]] = defaultdict(list)
    for item in items:
        groups[item.page_index].append(item)
    ordered_pages = sorted(groups)
    picked: list[Candidate] = []
    cursor = 0
    while len(picked) < limit:
        added = False
        for page in ordered_pages:
            if len(picked) >= limit:
                break
            group = groups[page]
            if cursor < len(group):
                picked.append(group[cursor])
                added = True
        if not added:
            break
        cursor += 1
    return picked


def _stratified_pick(
    pools: Mapping[str, Sequence[Candidate]],
    per_family: int,
    per_class: int,
) -> list[Candidate]:
    """Deterministic round-robin over classes, alternating detectable kinds."""
    prepared: dict[str, list[Candidate]] = {}
    for class_name in CLASSES:
        class_limit = min(per_class, CLASS_PICK_CAP.get(class_name, per_class))
        items = sorted(
            pools.get(class_name, []),
            key=lambda item: (
                not item.detectable_in_principle,
                item.page_index,
                round(item.bbox[1], 1),
                round(item.bbox[0], 1),
                item.identity,
            ),
        )
        detectables = [item for item in items if item.detectable_in_principle]
        undetectables = [item for item in items if not item.detectable_in_principle]
        detect_target = min(len(detectables), max(1, class_limit // 2))
        undetect_target = min(len(undetectables), class_limit - detect_target)
        detect_target = min(len(detectables), class_limit - undetect_target)
        ordered = _spread_by_page(detectables, detect_target)
        ordered.extend(_spread_by_page(undetectables, undetect_target))
        prepared[class_name] = ordered

    picked: list[Candidate] = []
    cursors = {class_name: 0 for class_name in CLASSES}
    while len(picked) < per_family:
        added = False
        for class_name in CLASSES:
            if len(picked) >= per_family:
                break
            items = prepared.get(class_name) or []
            cursor = cursors[class_name]
            if cursor < len(items):
                picked.append(items[cursor])
                cursors[class_name] = cursor + 1
                added = True
        if not added:
            break
    return picked


def build_family(entry: Mapping[str, Any], per_family: int, per_class: int) -> dict[str, Any]:
    family = str(entry.get("family"))
    data_root = entry.get("data_root")
    result: dict[str, Any] = {
        "family": family,
        "included": False,
        "skip_reason": None,
        "pages": 0,
        "native_pages": int((entry.get("pdf") or {}).get("native_pages") or 0),
        "classes": {},
    }
    if not entry.get("indexed"):
        result["skip_reason"] = "not_indexed"
        return result
    if result["native_pages"] == 0:
        result["skip_reason"] = "no_native_text_pages"
        return result
    if not data_root:
        result["skip_reason"] = "no_disposable_data_root"
        return result
    db_path = Path(data_root) / DB_FILENAME
    if not db_path.exists():
        result["skip_reason"] = "database_missing"
        return result

    from bim_engine.storage import Database

    db = Database.open_readonly(db_path)
    try:
        row = db.conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        if not row:
            result["skip_reason"] = "no_run"
            return result
        run_id = str(row["run_id"])
        pages = _page_rows(db, run_id)
        page_index = _page_index(pages)
        result["pages"] = len(pages)
        result["run_id"] = run_id

        pools: dict[str, list[Candidate]] = defaultdict(list)
        annotations, _identity_pages, _geometry_pages = _collect_annotations(
            db, run_id, page_index
        )
        pools["element_mark_dimension"] = [
            item for item in annotations if item.class_name == "element_mark_dimension"
        ]
        pools["unlabelled_dimension"] = [
            item for item in annotations if item.class_name == "unlabelled_dimension"
        ]
        pools["chain_member"] = _collect_chains(db, run_id, page_index)
        pools["named_level"] = _collect_levels(db, run_id, page_index)
        pools["property_statement_value"] = _collect_properties(db, run_id, page_index)
        pools["schedule_table_value"] = _collect_schedule_values(db, run_id, page_index)
    finally:
        db.close()

    for class_name in CLASSES:
        items = pools.get(class_name) or []
        result["classes"][class_name] = {
            "available": len(items),
            "available_detectable": sum(1 for item in items if item.detectable_in_principle),
            "available_undetectable": sum(1 for item in items if not item.detectable_in_principle),
        }

    picked = _stratified_pick(pools, per_family, per_class)
    plans: list[dict[str, Any]] = []
    for item in picked:
        for variant in item.variants:
            plans.append(
                {
                    "mutation_id": f"{family}:{len(plans):04d}",
                    "family": family,
                    "class_name": item.class_name,
                    "page_uid": item.page_uid,
                    "rel_path": item.rel_path,
                    "page_index": item.page_index,
                    "bbox": item.bbox,
                    "old_text": item.old_text,
                    "new_text": variant["new_text"],
                    "identity": item.identity,
                    "identity_scope": item.identity_scope,
                    "detectable_in_principle": item.detectable_in_principle,
                    "detectability_reason": item.detectability_reason,
                    "magnitude": variant.get("magnitude"),
                    "delta": variant.get("delta"),
                    "relative_delta": variant.get("relative_delta"),
                    "tolerance": variant.get("tolerance"),
                    "source_kind": item.source_kind,
                }
            )
    result["included"] = True
    result["plans"] = plans
    result["counts"] = {
        "selected": len(picked),
        "plans": len(plans),
        "detectable_plans": sum(1 for plan in plans if plan["detectable_in_principle"]),
        "undetectable_plans": sum(1 for plan in plans if not plan["detectable_in_principle"]),
        "by_class": {
            class_name: sum(1 for plan in plans if plan["class_name"] == class_name)
            for class_name in CLASSES
        },
    }
    return result


def _batches(plans: Sequence[Mapping[str, Any]], limit: int = 8) -> list[list[Mapping[str, Any]]]:
    """Pack plans into runs: <=8, distinct pages and distinct identities."""
    batches: list[dict[str, Any]] = []
    for plan in plans:
        page = str(plan["page_uid"])
        identity = str(plan["identity"] or plan["mutation_id"])
        placed = False
        for batch in batches:
            if len(batch["plans"]) >= limit:
                continue
            if page in batch["pages"] or identity in batch["identities"]:
                continue
            batch["plans"].append(plan)
            batch["pages"].add(page)
            batch["identities"].add(identity)
            placed = True
            break
        if not placed:
            batches.append(
                {
                    "plans": [plan],
                    "pages": {page},
                    "identities": {identity},
                }
            )
    return [batch["plans"] for batch in batches]


def build_ledger(
    inventory_path: Path,
    out_path: Path,
    summary_path: Path,
    per_family: int,
    per_class: int,
) -> dict[str, Any]:
    inventory = json.loads(inventory_path.read_text(encoding="utf-8-sig"))
    ledger: dict[str, Any] = {
        "phase": "EV-1B",
        "note": "Ledger contains drawing text; lives under %TEMP% only. Never read into a report.",
        "per_family": per_family,
        "per_class": per_class,
        "families": [],
    }
    summary: dict[str, Any] = {
        "phase": "EV-1B",
        "note": "Counts only; the ledger is under %TEMP% and was not read.",
        "families": [],
        "totals": {
            "families_included": 0,
            "families_skipped": 0,
            "plans": 0,
            "detectable_plans": 0,
            "undetectable_plans": 0,
            "batches": 0,
        },
        "by_class": {class_name: {"plans": 0, "detectable": 0, "undetectable": 0} for class_name in CLASSES},
    }

    for entry in inventory.get("families", []):
        family_result = build_family(entry, per_family, per_class)
        if not family_result.get("included"):
            summary["families"].append(
                {
                    "family": family_result["family"],
                    "included": False,
                    "skip_reason": family_result.get("skip_reason"),
                }
            )
            summary["totals"]["families_skipped"] += 1
            continue
        plans = family_result.pop("plans")
        batches = _batches(plans)
        family_result["batch_count"] = len(batches)
        family_result["batches"] = [
            {
                "batch_index": index,
                "plans": [plan["mutation_id"] for plan in batch],
                "pages": len({plan["page_uid"] for plan in batch}),
                "identities": len({plan["identity"] for plan in batch}),
            }
            for index, batch in enumerate(batches)
        ]
        ledger["families"].append({"family": family_result["family"], "plans": plans, "batches": family_result["batches"]})
        summary["families"].append(
            {
                "family": family_result["family"],
                "included": True,
                "pages": family_result["pages"],
                "classes": family_result["classes"],
                "counts": family_result["counts"],
                "batch_count": len(batches),
            }
        )
        summary["totals"]["families_included"] += 1
        summary["totals"]["plans"] += family_result["counts"]["plans"]
        summary["totals"]["detectable_plans"] += family_result["counts"]["detectable_plans"]
        summary["totals"]["undetectable_plans"] += family_result["counts"]["undetectable_plans"]
        summary["totals"]["batches"] += len(batches)
        for class_name in CLASSES:
            summary["by_class"][class_name]["plans"] += family_result["counts"]["by_class"].get(class_name, 0)
            summary["by_class"][class_name]["detectable"] += sum(
                1 for plan in plans if plan["class_name"] == class_name and plan["detectable_in_principle"]
            )
            summary["by_class"][class_name]["undetectable"] += sum(
                1 for plan in plans if plan["class_name"] == class_name and not plan["detectable_in_principle"]
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ledger, indent=1, ensure_ascii=False), encoding="utf-8")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Build the mutation ledger and a counts-only summary.")
    build.add_argument("--inventory", required=True)
    build.add_argument("--out", required=True)
    build.add_argument("--summary", required=True)
    build.add_argument("--per-family", type=int, default=24)
    build.add_argument("--per-class", type=int, default=4)
    args = parser.parse_args(argv)
    if args.command != "build":
        return 2
    summary = build_ledger(
        Path(args.inventory),
        Path(args.out),
        Path(args.summary),
        args.per_family,
        args.per_class,
    )
    print(json.dumps(summary["totals"], sort_keys=True))
    for class_name, values in summary["by_class"].items():
        print(f"{class_name}: {json.dumps(values, sort_keys=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
