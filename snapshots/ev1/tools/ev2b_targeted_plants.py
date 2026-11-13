"""EV-2B targeted chain-member plants and per-plant drift (counts only).

The EV-2A reviewer compared, per plant, the identity-run annotation row and the
mutated-run annotation row and found that (a) only 4 of 8 plants sat in a chain
whose identity-run class was ``all_members_agree`` (the only chains that can
ever show the chain-localised signature), and (b) 5 of 8 mutated rows changed
geometry or qualification relative to their identity row. EV-2A planted only
magnitudes of about 25 % and larger, so nothing was measured between the 2 %
admission tolerance and that range.

This tool does three read-only/measurement things, all reusing the EV-1B/EV-2A
pipeline unchanged (identity control, realised-delta guard, pixel-clean
stratum):

``population``  Step 2: per native family, count the chains and members that can
                ever be targeted: a member of a reconstructed chain whose
                identity-run class is ``all_members_agree`` and whose own row is
                ``supported``, ``corroborated``, ``geometry_stable`` with
                ``plausible_geometry_count = 1``.
``plant``       Step 3/4: plant up to 8 targeted typos per run (aim 4 ``mid``
                3-10 %, 2 ``high`` 10-100 %, 2 ``swap`` adjacent transposition
                >= 3 %) on distinct pages and chains, then compare the identity
                row and the mutated row and classify the drift.
``locate``      Step 5: write the private locator of the two unmutated set-b
                signature chains (file name and bounding boxes) under ``%TEMP%``
                only. The report says only that the file exists.
``assemble``    Merge counts-only step files into ``results_2b.json``.

Every published number is a count or a bucket name. Printed values, drawing
numbers, file names and bounding boxes never leave ``%TEMP%``.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import ev2a_chain_contradiction as ev2a
import ev1b_harness as harness
import ev1c_diagnose as diagnose
import ev1b_ledger as ledger_tool
from bim_engine.dimension_chain import (
    OUTCOME_DISAGREEMENT,
    detect_dimension_chains,
)
from bim_engine.storage import Database

DB_FILENAME = ev2a.DB_FILENAME
#: The three planted classes the phase names, with their aim per run.
PLAN_CLASSES = ("mid", "high", "swap")
PLAN_AIM = {"mid": 4, "high": 2, "swap": 2}
MAX_MUTATIONS_PER_RUN = 8

#: Published magnitude buckets. Percentages are never published as exact values.
MAGNITUDE_UNDER_2 = "under_2"
MAGNITUDE_2_3 = "2_3"
MAGNITUDE_3_10 = "3_10"
MAGNITUDE_10_100 = "10_100"
MAGNITUDE_GT_100 = "gt_100"
MAGNITUDES = (
    MAGNITUDE_UNDER_2,
    MAGNITUDE_2_3,
    MAGNITUDE_3_10,
    MAGNITUDE_10_100,
    MAGNITUDE_GT_100,
)

#: Drift classes for the identity-row versus mutated-row comparison.
DRIFT_NONE = "none"
DRIFT_EXTENT = "extent_shifted"
DRIFT_QUALIFICATION = "qualification_lost"
DRIFT_BOTH = "both"
DRIFT_UNCOMPARABLE = "uncomparable"
DRIFT_CLASSES = (
    DRIFT_NONE,
    DRIFT_EXTENT,
    DRIFT_QUALIFICATION,
    DRIFT_BOTH,
    DRIFT_UNCOMPARABLE,
)

EXTENT_TOLERANCE_PT = 0.01
MIN_SWAP_RELATIVE = 0.03
ADMISSION_TOLERANCE = ev2a.ADMISSION_TOLERANCE


# ---------------------------------------------------------------------------
# Magnitude buckets and shape generators (pure; unit-tested)
# ---------------------------------------------------------------------------


def magnitude_bucket(relative_delta: float | None) -> str | None:
    """Bucket a realised relative change. Never publishes the exact value."""

    if relative_delta is None:
        return None
    try:
        value = float(relative_delta)
    except (TypeError, ValueError):
        return None
    if not value > 0:
        return MAGNITUDE_UNDER_2
    if value < ADMISSION_TOLERANCE:
        return MAGNITUDE_UNDER_2
    if value < 0.03:
        return MAGNITUDE_2_3
    if value < 0.10:
        return MAGNITUDE_3_10
    if value <= 1.0:
        return MAGNITUDE_10_100
    return MAGNITUDE_GT_100


def _replace_digit(token: str, position: int, delta: int) -> str | None:
    digit = int(token[position]) + delta
    if digit < 0 or digit > 9:
        return None
    candidate = token[:position] + str(digit) + token[position + 1 :]
    if candidate == token or candidate[0] == "0":
        return None
    return candidate


def _drop_digit(token: str, position: int) -> str | None:
    candidate = token[:position] + token[position + 1 :]
    if not candidate or candidate[0] == "0":
        return None
    return candidate


def _swap_digits(token: str, position: int) -> str | None:
    if token[position] == token[position + 1]:
        return None
    candidate = token[:position] + token[position + 1] + token[position] + token[position + 2 :]
    if candidate == token or candidate[0] == "0":
        return None
    return candidate


def mid_candidate(token: str) -> str | None:
    """A middle-digit slip producing a 3-10 % change (a non-leading digit)."""

    old = float(token)
    for position in range(1, len(token)):
        for delta in (1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8, 9, -9):
            candidate = _replace_digit(token, position, delta)
            if candidate is None:
                continue
            relative = abs(float(candidate) - old) / old
            if 0.03 <= relative < 0.10:
                return candidate
    return None


def high_candidate(token: str) -> str | None:
    """A leading-digit slip or dropped digit producing a 10-100 % change."""

    old = float(token)
    for delta in (1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8, 9, -9):
        candidate = _replace_digit(token, 0, delta)
        if candidate is None:
            continue
        relative = abs(float(candidate) - old) / old
        if 0.10 <= relative <= 1.0:
            return candidate
    for position in range(len(token)):
        candidate = _drop_digit(token, position)
        if candidate is None:
            continue
        relative = abs(float(candidate) - old) / old
        if 0.10 <= relative <= 1.0:
            return candidate
    return None


def swap_candidate(token: str) -> str | None:
    """An adjacent transposition changing the value by at least 3 %."""

    old = float(token)
    for position in range(len(token) - 1):
        candidate = _swap_digits(token, position)
        if candidate is None:
            continue
        relative = abs(float(candidate) - old) / old
        if relative >= MIN_SWAP_RELATIVE:
            return candidate
    return None


SHAPE_BUILDERS = {
    "mid": mid_candidate,
    "high": high_candidate,
    "swap": swap_candidate,
}


def plan_candidates(token: str) -> dict[str, str]:
    """Every viable planted token for one printed integer token."""

    candidates: dict[str, str] = {}
    for name, builder in SHAPE_BUILDERS.items():
        candidate = builder(token)
        if candidate is not None:
            candidates[name] = candidate
    return candidates


def realised_relative_delta(old_text: str, new_text: str) -> float | None:
    pair = diagnose._changed_token(str(old_text), str(new_text))
    if pair is None:
        return None
    old_value, new_value, _step = pair
    if old_value <= 0:
        return None
    return abs(new_value - old_value) / old_value


# ---------------------------------------------------------------------------
# Targeting rule (pure; unit-tested)
# ---------------------------------------------------------------------------


def member_is_targetable(row: Mapping[str, Any], reading: ev2a.Reading | None) -> bool:
    """The phase's targeting rule for one chain member's identity row."""

    if reading is None:
        return False
    if str(row.get("status") or "") != "supported":
        return False
    if reading.corroboration != "corroborated":
        return False
    evidence = ev2a._object(row.get("evidence_json"))
    selection = ev2a._object(evidence.get("candidate_selection"))
    if selection.get("geometry_stable") is not True:
        return False
    plausible = selection.get("plausible_geometry_count")
    if not isinstance(plausible, int) or plausible != 1:
        return False
    if ev2a._integer_token(reading.printed_text) is None:
        return False
    return True


def chain_is_targetable(chain: ev2a.GeometricChain) -> bool:
    return classify_chain_class(chain) == ev2a.CHAIN_ALL_MEMBERS_AGREE


def classify_chain_class(chain: ev2a.GeometricChain) -> str:
    return str(ev2a.classify_chain(chain)["chain_class"])


def targetable_members(
    chain: ev2a.GeometricChain,
    row_by_key: Mapping[str, Mapping[str, Any]],
    reading_by_key: Mapping[str, ev2a.Reading],
) -> list[ev2a.Reading]:
    """Members of one ``all_members_agree`` chain that satisfy the rule."""

    if not chain_is_targetable(chain):
        return []
    result: list[ev2a.Reading] = []
    for segment in chain.segments:
        row = row_by_key.get(segment.annotation_key)
        if row is None:
            continue
        if member_is_targetable(row, reading_by_key.get(segment.annotation_key)):
            result.append(segment)
    return sorted(result, key=lambda item: (item.low, item.high, item.annotation_key))


# ---------------------------------------------------------------------------
# Drift classification (pure; unit-tested)
# ---------------------------------------------------------------------------


def _float_or_none(value: Any) -> float | None:
    return ev2a._as_float(value)


def extent_shifted(identity_row: Mapping[str, Any], mutated_row: Mapping[str, Any]) -> bool:
    for name in ("boundary0", "boundary1", "span_pt"):
        before = _float_or_none(identity_row.get(name))
        after = _float_or_none(mutated_row.get(name))
        if before is None or after is None:
            continue
        if abs(before - after) > EXTENT_TOLERANCE_PT:
            return True
    return False


def qualification_loss_reasons(mutated_row: Mapping[str, Any]) -> list[str]:
    """Why a mutated row is no longer usable by the reconstruction (or none).

    The reconstruction's owned gate is :func:`ev2a.reading_from_row`; a row that
    fails it has lost a geometry/scale/view/unit qualification. A plain status
    change from ``supported`` to ``ambiguous`` caused by the contradiction does
    not by itself remove the row from the read-only reconstruction, so status is
    reported separately instead of being counted as qualification loss.
    """

    excluded: Counter = Counter()
    reading = ev2a.reading_from_row(mutated_row, excluded)
    if reading is not None:
        return []
    return [str(reason) for reason in sorted(excluded)]


def classify_drift(
    identity_row: Mapping[str, Any] | None,
    mutated_row: Mapping[str, Any] | None,
    old_text: str,
    new_text: str,
) -> dict[str, Any]:
    """Compare the identity row and the mutated row (persisted fields only)."""

    block: dict[str, Any] = {
        "drift": DRIFT_UNCOMPARABLE,
        "extent_shifted": False,
        "qualification_lost": False,
        "qualification_reasons": [],
        "status_changed": False,
        "status_transition": "",
        "view_scale_changed": False,
        "view_assignment_changed": False,
        "unit_changed": False,
        "dimension_line_shifted": False,
        "corroboration_changed": False,
        "selection_changed": False,
        "text_length_preserved": _text_length_preserved(old_text, new_text),
    }
    if identity_row is None or mutated_row is None:
        return block

    extent = extent_shifted(identity_row, mutated_row)
    reasons = qualification_loss_reasons(mutated_row)
    qualification = bool(reasons)
    if extent and qualification:
        drift = DRIFT_BOTH
    elif extent:
        drift = DRIFT_EXTENT
    elif qualification:
        drift = DRIFT_QUALIFICATION
    else:
        drift = DRIFT_NONE
    before_status = str(identity_row.get("status") or "")
    after_status = str(mutated_row.get("status") or "")
    before_corroboration = ev2a._object(
        ev2a._object(identity_row.get("evidence_json")).get("measurement_corroboration")
    ).get("status")
    after_corroboration = ev2a._object(
        ev2a._object(mutated_row.get("evidence_json")).get("measurement_corroboration")
    ).get("status")
    before_selection = ev2a._object(
        ev2a._object(identity_row.get("evidence_json")).get("candidate_selection")
    )
    after_selection = ev2a._object(
        ev2a._object(mutated_row.get("evidence_json")).get("candidate_selection")
    )
    line_before = _float_or_none(identity_row.get("dimension_line"))
    line_after = _float_or_none(mutated_row.get("dimension_line"))
    block.update(
        {
            "drift": drift,
            "extent_shifted": extent,
            "qualification_lost": qualification,
            "qualification_reasons": reasons,
            "status_changed": before_status != after_status,
            "status_transition": (
                f"{before_status}->{after_status}" if before_status != after_status else ""
            ),
            "view_scale_changed": str(identity_row.get("view_scale_status") or "")
            != str(mutated_row.get("view_scale_status") or ""),
            "view_assignment_changed": str(identity_row.get("view_assignment") or "")
            != str(mutated_row.get("view_assignment") or ""),
            "unit_changed": str(identity_row.get("unit_status") or "")
            != str(mutated_row.get("unit_status") or ""),
            "dimension_line_shifted": (
                line_before is not None
                and line_after is not None
                and abs(line_before - line_after) > EXTENT_TOLERANCE_PT
            ),
            "corroboration_changed": before_corroboration != after_corroboration,
            "selection_changed": (
                before_selection.get("geometry_stable")
                != after_selection.get("geometry_stable")
                or before_selection.get("plausible_geometry_count")
                != after_selection.get("plausible_geometry_count")
            ),
        }
    )
    return block


def _text_length_preserved(old_text: str, new_text: str) -> bool:
    pair = diagnose._changed_token(str(old_text), str(new_text))
    if pair is not None:
        old_tokens = diagnose._NUMBER_RE.findall(str(old_text))
        new_tokens = diagnose._NUMBER_RE.findall(str(new_text))
        if len(old_tokens) == len(new_tokens):
            changed = [
                index
                for index, pair_tokens in enumerate(zip(old_tokens, new_tokens))
                if pair_tokens[0] != pair_tokens[1]
            ]
            if len(changed) == 1:
                index = changed[0]
                return len(old_tokens[index]) == len(new_tokens[index])
    return len(str(old_text)) == len(str(new_text))


# ---------------------------------------------------------------------------
# Population census (step 2)
# ---------------------------------------------------------------------------


@dataclass
class FamilyCensus:
    family: str
    pages: int = 0
    annotations: int = 0
    readings: int = 0
    chains: int = 0
    agree_chains: int = 0
    chains_with_targetable: int = 0
    targetable_members: int = 0
    value_free_members: int = 0
    shape_options: Counter = field(default_factory=Counter)

    def as_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "pages": self.pages,
            "annotations": self.annotations,
            "readings_included": self.readings,
            "reconstructed_chains": self.chains,
            "all_members_agree_chains": self.agree_chains,
            "chains_with_targetable_member": self.chains_with_targetable,
            "targetable_members": self.targetable_members,
            "value_free_members": self.value_free_members,
            "shape_options": {name: int(self.shape_options.get(name, 0)) for name in PLAN_CLASSES},
        }


def _inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return {
        str(entry.get("family")): dict(entry)
        for entry in payload.get("families", [])
    }


def _native_entries(inventory: Mapping[str, Mapping[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    entries: list[tuple[str, dict[str, Any]]] = []
    for family, entry in sorted(inventory.items()):
        if not entry.get("indexed") or not entry.get("data_root"):
            continue
        if int((entry.get("pdf") or {}).get("native_pages") or 0) <= 0:
            continue
        root = Path(str(entry["data_root"]))
        if not (root / DB_FILENAME).exists():
            continue
        entries.append((family, dict(entry)))
    return entries


def census_family(family: str, entry: Mapping[str, Any]) -> FamilyCensus:
    payload = ev2a.read_run(Path(str(entry["data_root"])))
    census = FamilyCensus(family=family)
    if not payload.get("available"):
        return census
    census.pages = int(payload["pages"])
    census.annotations = len(payload["rows"])
    readings: list[ev2a.Reading] = []
    reading_by_key: dict[str, ev2a.Reading] = {}
    for row in payload["rows"]:
        reading = ev2a.reading_from_row(row)
        if reading is None:
            continue
        readings.append(reading)
        reading_by_key[reading.annotation_key] = reading
    row_by_key = {str(row["annotation_key"]): row for row in payload["rows"]}
    census.readings = len(readings)
    chains, _refused = ev2a.build_chains(readings)
    census.chains = len(chains)
    for chain in chains:
        if classify_chain_class(chain) != ev2a.CHAIN_ALL_MEMBERS_AGREE:
            continue
        census.agree_chains += 1
        members = targetable_members(chain, row_by_key, reading_by_key)
        if not members:
            continue
        census.chains_with_targetable += 1
        for member in members:
            census.targetable_members += 1
            if member.value_free:
                census.value_free_members += 1
            token = ev2a._integer_token(member.printed_text)
            if token is None:
                continue
            for name in plan_candidates(token):
                census.shape_options[name] += 1
    return census


def population_counts(inventory_path: Path) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    families: list[dict[str, Any]] = []
    totals = Counter()
    for family, entry in _native_entries(inventory):
        census = census_family(family, entry)
        families.append(census.as_dict())
        totals["families"] += 1
        totals["pages"] += census.pages
        totals["annotations"] += census.annotations
        totals["reconstructed_chains"] += census.chains
        totals["all_members_agree_chains"] += census.agree_chains
        totals["chains_with_targetable_member"] += census.chains_with_targetable
        totals["targetable_members"] += census.targetable_members
        totals["value_free_members"] += census.value_free_members
    return {
        "families": families,
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "targeting_rule": (
            "member of a reconstructed chain whose identity-run class is "
            "all_members_agree; the member's own row is status=supported, "
            "corroboration=corroborated, candidate_selection.geometry_stable=true "
            "and plausible_geometry_count=1"
        ),
    }


# ---------------------------------------------------------------------------
# Target plans (step 3)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Target:
    family: str
    page_uid: str
    annotation_key: str
    rel_path: str
    page_index: int
    bbox: tuple[float, float, float, float]
    old_text: str
    token: str
    chain_key: str
    value_free: bool
    options: Mapping[str, str]


def _rel_page(
    conn: Any, run_id: str, page_uid: str
) -> tuple[str, int] | None:
    row = conn.execute(
        "SELECT rp.page_index, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? AND rp.page_uid = ?",
        (run_id, page_uid),
    ).fetchone()
    if not row:
        return None
    return str(row["rel_path"]), int(row["page_index"])


def build_targets(
    inventory: Mapping[str, Mapping[str, Any]],
    families: Sequence[str],
) -> tuple[list[Target], list[dict[str, Any]]]:
    """Every targetable chain member in the selected families, one plan per chain."""

    targets: list[Target] = []
    rejected: list[dict[str, Any]] = []
    for family in families:
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        data_root = Path(str(entry["data_root"]))
        if not (data_root / DB_FILENAME).exists():
            rejected.append({"family": family, "reason": "database_missing"})
            continue
        payload = ev2a.read_run(data_root)
        if not payload.get("available"):
            rejected.append({"family": family, "reason": "run_missing"})
            continue
        readings: list[ev2a.Reading] = []
        reading_by_key: dict[str, ev2a.Reading] = {}
        for row in payload["rows"]:
            reading = ev2a.reading_from_row(row)
            if reading is None:
                continue
            readings.append(reading)
            reading_by_key[reading.annotation_key] = reading
        row_by_key = {str(row["annotation_key"]): row for row in payload["rows"]}
        chains, _refused = ev2a.build_chains(readings)
        conn = ev2a._open_ro(data_root)
        try:
            for chain in chains:
                if classify_chain_class(chain) != ev2a.CHAIN_ALL_MEMBERS_AGREE:
                    continue
                for member in targetable_members(chain, row_by_key, reading_by_key):
                    if member.text_bbox is None:
                        continue
                    location = _rel_page(conn, str(payload["run_id"]), member.page_uid)
                    if location is None:
                        rejected.append(
                            {"family": family, "reason": "page_location_missing"}
                        )
                        continue
                    token = ev2a._integer_token(member.printed_text)
                    if token is None:
                        continue
                    options = plan_candidates(token)
                    if not options:
                        rejected.append(
                            {"family": family, "reason": "no_viable_shape"}
                        )
                        continue
                    targets.append(
                        Target(
                            family=family,
                            page_uid=member.page_uid,
                            annotation_key=member.annotation_key,
                            rel_path=location[0],
                            page_index=location[1],
                            bbox=tuple(float(value) for value in member.text_bbox),
                            old_text=member.printed_text,
                            token=token,
                            chain_key=(
                                f"{chain.page_uid}:{chain.view_key}:"
                                f"{chain.orientation}:{round(chain.start, 2)}:"
                                f"{round(chain.end, 2)}"
                            ),
                            value_free=bool(member.value_free),
                            options=options,
                        )
                    )
                    break
        finally:
            conn.close()
    return targets, rejected


def _spread_order(
    targets: Sequence[Target],
    chosen: Sequence[Target],
) -> list[Target]:
    """Order targets so consecutive picks rotate across families and chains."""

    def rank(target: Target) -> tuple[Any, ...]:
        family_load = sum(1 for item in chosen if item.family == target.family)
        return (family_load, target.family, target.chain_key, target.annotation_key)

    return sorted(targets, key=rank)


def select_plans(
    targets: Sequence[Target],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Pick at most 8 plans, aiming 4 mid / 2 high / 2 swap on distinct chains."""

    chosen: list[Target] = []
    plans: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    used_chains: set[str] = set()
    used_pages: set[tuple[str, str]] = set()
    position = 0
    for plan_class in PLAN_CLASSES:
        for _ in range(PLAN_AIM[plan_class]):
            if len(plans) >= MAX_MUTATIONS_PER_RUN:
                break
            picked: Target | None = None
            for target in _spread_order(targets, chosen):
                if target.chain_key in used_chains:
                    continue
                if (target.family, target.page_uid) in used_pages:
                    continue
                if plan_class not in target.options:
                    continue
                picked = target
                break
            if picked is None:
                rejected.append(
                    {"family": "", "plan_class": plan_class, "reason": "no_target_left"}
                )
                continue
            used_chains.add(picked.chain_key)
            used_pages.add((picked.family, picked.page_uid))
            chosen.append(picked)
            new_token = picked.options[plan_class]
            new_text = str(picked.old_text).replace(str(picked.token), new_token, 1)
            realised = realised_relative_delta(picked.old_text, new_text)
            if realised is None or realised <= ADMISSION_TOLERANCE:
                rejected.append(
                    {
                        "family": picked.family,
                        "plan_class": plan_class,
                        "reason": "realised_inside_admission_tolerance",
                    }
                )
                continue
            bucket = magnitude_bucket(realised)
            if plan_class == "mid" and bucket != MAGNITUDE_3_10:
                rejected.append(
                    {
                        "family": picked.family,
                        "plan_class": plan_class,
                        "reason": "realised_outside_planned_bucket",
                    }
                )
                continue
            if plan_class == "high" and bucket != MAGNITUDE_10_100:
                rejected.append(
                    {
                        "family": picked.family,
                        "plan_class": plan_class,
                        "reason": "realised_outside_planned_bucket",
                    }
                )
                continue
            plans.append(
                {
                    "family": picked.family,
                    "page_uid": picked.page_uid,
                    "relation_key": picked.chain_key,
                    "rel_path": picked.rel_path,
                    "page_index": picked.page_index,
                    "bbox": list(picked.bbox),
                    "old_text": picked.old_text,
                    "new_text": new_text,
                    "identity": (
                        f"EV2B:{picked.page_uid}:{picked.chain_key}:"
                        f"{picked.annotation_key}"
                    ),
                    "identity_scope": "rj1_chain_segment_targeted",
                    "class_name": "chain_member",
                    "mutation_id": f"{picked.family}:ev2b:{position}:{plan_class}",
                    "position": position,
                    "magnitude": plan_class,
                    "plan_class": plan_class,
                    "magnitude_bucket": bucket,
                    "relative_delta": round(float(realised), 6),
                    "realised_delta": round(float(realised), 6),
                    "segment_value_mm": round(float(picked.token), 6),
                    "value_free": picked.value_free,
                    "detectable_in_principle": True,
                    "detectability_reason": "rj1_all_members_agree_chain_member",
                    "source_kind": "dimension_chain_segment",
                }
            )
            position += 1
    return plans, rejected


# ---------------------------------------------------------------------------
# Planting (step 3/4)
# ---------------------------------------------------------------------------


def _annotation_view(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "annotation_key": str(row.get("annotation_key") or ""),
            "page_uid": str(row.get("page_uid") or ""),
            "text_bbox": ev2a._bbox(row.get("text_bbox_json")),
            "printed_text": str(row.get("printed_text") or ""),
        }
        for row in rows
    ]


def _rj1_hit(
    result: Any,
    page_uid: str | None,
    annotation_key: str,
) -> tuple[bool, int]:
    """Did the engine's own R-J1 pass report a disagreement touching this plant?"""

    hits = 0
    plant_hit = False
    for chain in result.chains:
        if chain.outcome != OUTCOME_DISAGREEMENT:
            continue
        hits += 1
        if page_uid is not None and str(chain.page_uid) == str(page_uid):
            plant_hit = True
        if annotation_key in {segment.annotation_key for segment in chain.segments}:
            plant_hit = True
    return plant_hit, hits


def planted_counts(
    inventory_path: Path,
    work_root: Path,
    ledger_out: Path,
    out_path: Path,
    step_timeout: int,
    families: Sequence[str],
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    targets, target_rejected = build_targets(inventory, families)
    raw_plans, selection_rejected = select_plans(targets)
    plans, guard_rejected = diagnose.apply_realised_delta_guard(raw_plans)

    plans_by_family: dict[str, list[dict[str, Any]]] = {}
    for plan in plans:
        plans_by_family.setdefault(str(plan["family"]), []).append(plan)
    ledger: dict[str, Any] = {
        "phase": "EV-2B",
        "note": "Private derived ledger under %TEMP%.",
        "plan_rejected": target_rejected + selection_rejected,
        "families": [
            {"family": family, "plans": family_plans}
            for family, family_plans in sorted(plans_by_family.items())
        ],
    }
    _write(ledger_out, ledger)

    results: dict[str, Any] = {
        "step": "3_4_targeted_plants_and_drift",
        "note": "Counts and bucket names only; private ledger and roots outside the repo.",
        "targets_available": len(targets),
        "targets_rejected": len(target_rejected),
        "targets_rejected_reasons": _counts(
            Counter(str(item.get("reason")) for item in target_rejected)
        ),
        "plans_built": len(raw_plans),
        "plans_selected": len(plans),
        "plan_rejected": len(selection_rejected) + len(guard_rejected),
        "plan_rejected_reasons": _counts(
            Counter(str(item.get("reason")) for item in selection_rejected)
        ),
        "plan_rejected_realised_delta": len(guard_rejected),
        "by_class_planned": {
            name: sum(1 for plan in plans if plan["plan_class"] == name)
            for name in PLAN_CLASSES
        },
        "batches": 0,
        "batch_errors": 0,
        "planted": 0,
        "clean": 0,
        "identity_delta": {"findings": 0, "comparisons": 0},
        "signature_present": 0,
        "rj1_caught": 0,
        "shown_anywhere": 0,
        "missed": 0,
        "engine_disagreements_identity": 0,
        "engine_disagreements_mutated": 0,
        "mutated_member_corroboration": Counter(),
        "mutated_member_value_free": Counter(),
        "mutated_member_excluded": Counter(),
        "near_mutated_chain_class": Counter(),
        "status_transition": Counter(),
        "drift": Counter(),
        "drift_by_magnitude": {
            bucket: Counter() for bucket in MAGNITUDES
        },
        "magnitude": {bucket: Counter() for bucket in MAGNITUDES},
        "planned_class": {name: Counter() for name in PLAN_CLASSES},
        "text_length_preserved": 0,
        "text_length_not_preserved": 0,
        "drifting_total": 0,
        "drifting_text_length_preserved": 0,
        "dimension_line_shifted": 0,
        "field_changes": Counter(),
        "identity_row_not_found": 0,
        "mutated_row_not_found": 0,
        "realised_text_confirmed": 0,
        "realised_text_mismatch": 0,
        "realised_bucket_confirmed": 0,
        "realised_bucket_mismatch": 0,
        "plans": [],
    }
    for family, family_plans in sorted(plans_by_family.items()):
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        source_root = Path(str(entry["data_root"])).parent / "src"
        if not source_root.is_dir():
            results["batch_errors"] += 1
            continue
        baseline = harness._baseline_counts(Path(str(entry["data_root"])))
        batch_root = Path(work_root) / family / "batch-00"
        batch_root.mkdir(parents=True, exist_ok=True)
        mutated_src = batch_root / "mutated_src"
        identity_src = batch_root / "identity_src"
        mutated_data = batch_root / "mutated_data"
        identity_data = batch_root / "identity_data"
        edit_records = harness._apply_mutations(
            source_root, mutated_src, family_plans, batch_root / "edit", identity=False
        )
        harness._apply_mutations(
            source_root, identity_src, family_plans, batch_root / "identity_edit", identity=True
        )
        mutated_run, mutated_error = harness.run_production(
            mutated_src, mutated_data, step_timeout
        )
        identity_run, identity_error = harness.run_production(
            identity_src, identity_data, step_timeout
        )
        results["batches"] += 1
        if mutated_error or identity_error:
            results["batch_errors"] += 1
            continue

        classification = harness.classify_batch(
            family_plans, edit_records, mutated_data, identity_data
        )
        results["planted"] += int(classification.get("planted") or 0)
        identity_block = classification.get("identity") or {}
        results["identity_delta"]["findings"] += int(
            identity_block.get("findings") or 0
        ) - int(baseline.get("findings") or 0)
        results["identity_delta"]["comparisons"] += int(
            identity_block.get("comparisons") or 0
        ) - int(baseline.get("comparisons") or 0)
        records = {record["mutation_id"]: record for record in edit_records}
        statuses = {
            str(item["mutation_id"]): item
            for item in classification.get("classification", [])
        }

        identity_payload = ev2a.read_run(identity_data)
        mutated_payload = ev2a.read_run(mutated_data)
        if not identity_payload.get("available") or not mutated_payload.get("available"):
            results["batch_errors"] += 1
            continue

        identity_conn = ev2a._open_ro(identity_data)
        try:
            identity_page_map = harness._page_map(
                identity_conn, str(identity_payload["run_id"])
            )
        finally:
            identity_conn.close()
        mutated_conn = ev2a._open_ro(mutated_data)
        try:
            mutated_page_map = harness._page_map(
                mutated_conn, str(mutated_payload["run_id"])
            )
        finally:
            mutated_conn.close()

        identity_rows = {
            str(row["annotation_key"]): row for row in identity_payload["rows"]
        }
        mutated_rows = {
            str(row["annotation_key"]): row for row in mutated_payload["rows"]
        }
        identity_near = _annotation_view(identity_payload["rows"])
        mutated_near = _annotation_view(mutated_payload["rows"])

        identity_db = Database.open_readonly(identity_data / DB_FILENAME)
        try:
            identity_engine = detect_dimension_chains(
                identity_db, str(identity_payload["run_id"])
            )
            results["engine_disagreements_identity"] += identity_engine.disagreements
        finally:
            identity_db.close()
        mutated_db = Database.open_readonly(mutated_data / DB_FILENAME)
        try:
            mutated_engine = detect_dimension_chains(
                mutated_db, str(mutated_payload["run_id"])
            )
            results["engine_disagreements_mutated"] += mutated_engine.disagreements
        finally:
            mutated_db.close()

        mutated_readings = [
            reading
            for row in mutated_payload["rows"]
            if (reading := ev2a.reading_from_row(row)) is not None
        ]
        chains, _refused = ev2a.build_chains(mutated_readings)
        chain_by_key: dict[str, ev2a.GeometricChain] = {}
        for chain in chains:
            for segment in chain.segments:
                chain_by_key.setdefault(segment.annotation_key, chain)

        for plan in family_plans:
            record = records.get(str(plan["mutation_id"])) or {}
            if not record.get("planted"):
                continue
            item = statuses.get(str(plan["mutation_id"])) or {}
            status = str(item.get("status") or "MISSED")
            plan_class = str(plan["plan_class"])
            key = (str(plan["family"]), int(plan["page_index"]), str(plan["rel_path"]))
            identity_page = identity_page_map.get((key[2], key[1]))
            mutated_page = mutated_page_map.get((key[2], key[1]))
            identity_annotation = (
                diagnose._near_annotation(
                    identity_near, identity_page, str(plan["old_text"]), plan["bbox"]
                )
                if identity_page
                else None
            )
            mutated_annotation = (
                diagnose._near_annotation(
                    mutated_near, mutated_page, str(plan["new_text"]), plan["bbox"]
                )
                if mutated_page
                else None
            )
            identity_row = (
                identity_rows.get(str(identity_annotation["annotation_key"]))
                if identity_annotation
                else None
            )
            mutated_row = (
                mutated_rows.get(str(mutated_annotation["annotation_key"]))
                if mutated_annotation
                else None
            )
            if identity_row is None:
                results["identity_row_not_found"] += 1
            if mutated_row is None:
                results["mutated_row_not_found"] += 1
            # The planted value is asserted from the mutated run's own persisted row,
            # not from the plan text.
            matches = bool(
                mutated_row is not None
                and str(mutated_row.get("printed_text") or "").strip()
                == str(plan["new_text"]).strip()
            )
            confirmed_relative = (
                realised_relative_delta(
                    str(plan["old_text"]),
                    str(mutated_row.get("printed_text") or ""),
                )
                if mutated_row is not None
                else None
            )
            bucket_confirmed = (
                magnitude_bucket(confirmed_relative) == str(plan["magnitude_bucket"])
            )
            if matches:
                results["realised_text_confirmed"] += 1
            else:
                results["realised_text_mismatch"] += 1
            if bucket_confirmed:
                results["realised_bucket_confirmed"] += 1
            else:
                results["realised_bucket_mismatch"] += 1
            drift = classify_drift(
                identity_row,
                mutated_row,
                str(plan["old_text"]),
                str(plan["new_text"]),
            )
            bucket = str(plan["magnitude_bucket"])
            results["drift"][drift["drift"]] += 1
            results["drift_by_magnitude"].setdefault(
                bucket, Counter()
            )[drift["drift"]] += 1
            results["magnitude"].setdefault(bucket, Counter())["planted"] += 1
            class_block = results["planned_class"][plan_class]
            class_block["planted"] += 1
            class_block["drift_" + drift["drift"]] += 1
            if not record.get("edit_unclean"):
                results["clean"] += 1
                results["magnitude"].setdefault(bucket, Counter())["clean"] += 1
                class_block["clean"] += 1
            if drift["text_length_preserved"]:
                results["text_length_preserved"] += 1
            else:
                results["text_length_not_preserved"] += 1
            if drift["drift"] not in (DRIFT_NONE, DRIFT_UNCOMPARABLE):
                results["drifting_total"] += 1
                if drift["text_length_preserved"]:
                    results["drifting_text_length_preserved"] += 1
            if drift["dimension_line_shifted"]:
                results["dimension_line_shifted"] += 1
            for name in (
                "status_changed",
                "view_scale_changed",
                "view_assignment_changed",
                "unit_changed",
                "corroboration_changed",
                "selection_changed",
            ):
                if drift[name]:
                    results["field_changes"][name] += 1
            if drift["status_transition"]:
                results["status_transition"][drift["status_transition"]] += 1

            signature_present = False
            near_class = ""
            if mutated_row is not None:
                mutated_key = str(mutated_row["annotation_key"])
                mutated_reading = next(
                    (
                        reading
                        for reading in mutated_readings
                        if reading.annotation_key == mutated_key
                    ),
                    None,
                )
                if mutated_reading is not None:
                    results["mutated_member_corroboration"][
                        mutated_reading.corroboration
                    ] += 1
                    results["mutated_member_value_free"][
                        str(mutated_reading.value_free)
                    ] += 1
                else:
                    results["mutated_member_excluded"]["outside_reconstruction"] += 1
                chain = chain_by_key.get(mutated_key)
                if chain is not None:
                    block = ev2a.classify_chain(chain)
                    near_class = str(block["chain_class"])
                    results["near_mutated_chain_class"][near_class] += 1
                    signature_present = bool(block["signature"])
                results["magnitude"].setdefault(bucket, Counter())[
                    "signature" if signature_present else "no_signature"
                ] += 1
                class_block[
                    "signature" if signature_present else "no_signature"
                ] += 1
            if signature_present:
                results["signature_present"] += 1

            rj1_hit = False
            if mutated_row is not None:
                rj1_hit, _hits = _rj1_hit(
                    mutated_engine, mutated_page, str(mutated_row["annotation_key"])
                )
            if rj1_hit:
                results["rj1_caught"] += 1
                results["magnitude"].setdefault(bucket, Counter())["rj1_caught"] += 1
                class_block["rj1_caught"] += 1
            if status in ("CAUGHT", "SHOWN_AS_QUESTION"):
                results["shown_anywhere"] += 1
                results["magnitude"].setdefault(bucket, Counter())[
                    "shown_anywhere"
                ] += 1
                class_block["shown_anywhere"] += 1
            else:
                results["missed"] += 1
                results["magnitude"].setdefault(bucket, Counter())["missed"] += 1
                class_block["missed"] += 1
            results["plans"].append(
                {
                    "family": str(plan["family"]),
                    "plan_class": plan_class,
                    "magnitude_bucket": bucket,
                    "drift": drift["drift"],
                    "extent_shifted": drift["extent_shifted"],
                    "qualification_lost": drift["qualification_lost"],
                    "status_changed": drift["status_changed"],
                    "text_length_preserved": drift["text_length_preserved"],
                    "signature": signature_present,
                    "near_chain_class": near_class,
                    "rj1_caught": rj1_hit,
                    "shown_anywhere": status in ("CAUGHT", "SHOWN_AS_QUESTION"),
                    "edit_clean": not bool(record.get("edit_unclean")),
                    "mutated_text_matches_plan": matches,
                    "realised_bucket_confirmed": bucket_confirmed,
                }
            )

    for name in ("drift", "mutated_member_corroboration", "mutated_member_value_free",
                 "mutated_member_excluded", "near_mutated_chain_class",
                 "status_transition", "field_changes"):
        results[name] = _counts(results[name])
    for name in ("drift_by_magnitude", "magnitude", "planned_class"):
        results[name] = {
            key: _counts(value) for key, value in results[name].items()
        }
    _write(out_path, results)
    return results


# ---------------------------------------------------------------------------
# Locator for the two unmutated set-b signatures (step 5, private only)
# ---------------------------------------------------------------------------


def locate_untouched_signatures(
    inventory_path: Path, out_path: Path
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    entry = inventory.get("set-b")
    payload_locator: dict[str, Any] = {"phase": "EV-2B", "chains": []}
    if not entry or not entry.get("data_root"):
        _write(out_path, payload_locator)
        return {"written": 0}
    data_root = Path(str(entry["data_root"]))
    payload = ev2a.read_run(data_root)
    if not payload.get("available"):
        _write(out_path, payload_locator)
        return {"written": 0}
    readings = [
        reading
        for row in payload["rows"]
        if (reading := ev2a.reading_from_row(row)) is not None
    ]
    row_by_key = {str(row["annotation_key"]): row for row in payload["rows"]}
    chains, _refused = ev2a.build_chains(readings)
    conn = ev2a._open_ro(data_root)
    try:
        page_locations = {
            str(row["page_uid"]): (str(row["rel_path"]), int(row["page_index"]))
            for row in conn.execute(
                "SELECT rp.page_uid, rp.page_index, rf.rel_path FROM run_pages rp "
                "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                "WHERE rp.run_id = ?",
                (str(payload["run_id"]),),
            ).fetchall()
        }
    finally:
        conn.close()
    for chain in chains:
        block = ev2a.classify_chain(chain)
        if not block["signature"]:
            continue
        location = page_locations.get(chain.page_uid)
        payload_locator["chains"].append(
            {
                "family": "set-b",
                "rel_path": location[0] if location else "",
                "page_index": location[1] if location else None,
                "chain_extent_pt": [round(chain.start, 2), round(chain.end, 2)],
                "dimension_line_pt": round(chain.chain_line, 2),
                "members": [
                    {
                        "annotation_key": segment.annotation_key,
                        "bbox": list(segment.text_bbox) if segment.text_bbox else None,
                        "corroboration": segment.corroboration,
                        "is_contradicted": segment.corroboration == "contradicted",
                    }
                    for segment in chain.segments
                ],
                "overall": {
                    "annotation_key": chain.overall.annotation_key,
                    "bbox": (
                        list(chain.overall.text_bbox)
                        if chain.overall.text_bbox
                        else None
                    ),
                },
            }
        )
    _write(out_path, payload_locator)
    return {"written": len(payload_locator["chains"])}


# ---------------------------------------------------------------------------
# Assemble (counts-only public result)
# ---------------------------------------------------------------------------


def published_strings(payload: Any) -> list[str]:
    strings: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, Mapping):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(payload)
    return strings


def published_privacy_scan(payload: Any, *, max_string: int = 300) -> dict[str, int]:
    """Scan the published file for drawing text or any percentage figure."""

    strings = published_strings(payload)
    numeric_only = [
        text
        for text in strings
        if text.strip().lstrip("+-").replace(".", "", 1).isdigit()
    ]
    percent_figures = [text for text in strings if "%" in text]
    dimension_like = [
        text
        for text in strings
        if len(text.split()) == 2 and text.split()[1] == "mm"
    ]
    file_like = [
        text
        for text in strings
        if text.lower().endswith((".pdf", ".sqlite3", ".json", ".py"))
    ]
    long_strings = [text for text in strings if len(text) > max_string]
    suspicious = (
        len(numeric_only)
        + len(percent_figures)
        + len(dimension_like)
        + len(file_like)
        + len(long_strings)
    )
    return {
        "string_values": len(strings),
        "numeric_only": len(numeric_only),
        "percent_figures": len(percent_figures),
        "dimension_like": len(dimension_like),
        "file_like": len(file_like),
        "too_long": len(long_strings),
        "suspicious": suspicious,
    }


def assemble(
    population_path: Path,
    planted_path: Path | None,
    locator_count: int,
    out_path: Path,
) -> dict[str, Any]:
    population = json.loads(Path(population_path).read_text(encoding="utf-8"))
    payload: dict[str, Any] = {
        "phase": "EV-2B",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts and bucket names only. The private ledger, mutated roots and "
            "the untouched-signature locator stay under the private temp root and "
            "were not read into this file."
        ),
        "method": {
            "targeting": (
                "a member of a reconstructed chain whose identity-run class is "
                "all_members_agree and whose own identity row is supported, "
                "corroborated, geometry_stable with plausible_geometry_count=1"
            ),
            "magnitudes": (
                "mid: middle-digit slip in bucket 3_10; high: leading-digit slip or "
                "dropped digit in bucket 10_100; swap: adjacent transposition "
                "changing the value by at least the swap floor; a realised change "
                "inside the admission tolerance is plan_rejected"
            ),
            "planting": (
                "EV-1B pipeline unchanged: identity control, realised-delta guard, "
                "pixel-clean stratum; at most 8 mutations on distinct pages and "
                "chains per run"
            ),
            "drift": (
                "identity-row versus mutated-row persisted-field comparison; "
                "extent_shifted on a boundary/span move above tolerance; "
                "qualification_lost when the row leaves the reconstruction"
            ),
        },
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any mutation or chain",
            "the planted population is not a statistical sample of real drafting errors",
            "the signature is a single-run state, not proof that the printed value is wrong",
        ],
        "population": population,
        "locators": {
            "written": int(locator_count),
            "location_class": "private_temp_only",
        },
        "privacy": {},
    }
    if planted_path is not None and Path(planted_path).exists():
        planted = json.loads(Path(planted_path).read_text(encoding="utf-8"))
        # The step-file note names the private temp root; the published file has
        # its own note and must not carry a path-looking label.
        planted.pop("note", None)
        payload["planted"] = planted
        clean = int(planted.get("clean") or 0)
        targetable = int((population.get("totals") or {}).get("targetable_members") or 0)
        payload["separation"] = {
            "targetable_members": targetable,
            "planted_clean": clean,
            "planted_signature_present": int(planted.get("signature_present") or 0),
            "planted_rj1_caught": int(planted.get("rj1_caught") or 0),
            "planted_shown_anywhere": int(planted.get("shown_anywhere") or 0),
            "drift": planted.get("drift") or {},
            "drift_rule": (
                "a typo that leaves the chain (extent or qualification drift) cannot "
                "be seen by any chain-localised check; the signature can only fire on "
                "a non-drifting contradictory member"
            ),
        }
    payload["privacy"] = published_privacy_scan(payload)
    _write(out_path, payload)
    return payload


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _counts(counter: Mapping[Any, int]) -> dict[str, int]:
    return {str(key): int(value) for key, value in sorted(counter.items(), key=lambda pair: str(pair[0]))}


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    population = sub.add_parser("population", help="Count targetable chains and members.")
    population.add_argument("--inventory", required=True)
    population.add_argument("--out", required=True)

    plant = sub.add_parser("plant", help="Plant targeted typos and classify drift.")
    plant.add_argument("--inventory", required=True)
    plant.add_argument("--work-root", required=True)
    plant.add_argument("--ledger-out", required=True)
    plant.add_argument("--out", required=True)
    plant.add_argument("--families", default="set-a,set-b")
    plant.add_argument("--step-timeout", type=int, default=2400)

    locate = sub.add_parser("locate", help="Write the private untouched-signature locator.")
    locate.add_argument("--inventory", required=True)
    locate.add_argument("--out", required=True)

    merge = sub.add_parser("assemble", help="Merge counts-only step files.")
    merge.add_argument("--population", required=True)
    merge.add_argument("--planted", default=None)
    merge.add_argument("--locator-count", type=int, default=0)
    merge.add_argument("--out", required=True)

    args = parser.parse_args(argv)
    if args.command == "population":
        payload = population_counts(Path(args.inventory))
        _write(Path(args.out), payload)
        print(json.dumps(payload["totals"], sort_keys=True))
        return 0
    if args.command == "plant":
        families = [item.strip() for item in args.families.split(",") if item.strip()]
        results = planted_counts(
            Path(args.inventory),
            Path(args.work_root),
            Path(args.ledger_out),
            Path(args.out),
            args.step_timeout,
            families,
        )
        print(
            json.dumps(
                {
                    key: results[key]
                    for key in (
                        "targets_available",
                        "plans_built",
                        "plans_selected",
                        "planted",
                        "clean",
                        "signature_present",
                        "rj1_caught",
                        "shown_anywhere",
                        "missed",
                    )
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "locate":
        result = locate_untouched_signatures(Path(args.inventory), Path(args.out))
        print(json.dumps(result, sort_keys=True))
        return 0
    if args.command == "assemble":
        payload = assemble(
            Path(args.population),
            Path(args.planted) if args.planted else None,
            args.locator_count,
            Path(args.out),
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
