"""CORE-Q12R2 correspondence-package invariant checker (read-only).

Usage:
    python verify_correspondence_package.py \
        --package snapshots/core_q12/data/correspondence-package.json \
        --summary snapshots/core_q12/data/summary.json \
        --q11 snapshots/core_q11/engineer-review-package.json \
        --q11-summary snapshots/core_q11/readiness-summary.json \
        --q11-inputs snapshots/core_q11/data/reconciliation-inputs.json \
        --out snapshots/core_q12/adversarial-checks.json

The checker independently re-reads the CORE-Q11 relationship candidates and the
sanitised Q12 system records. It does not accept a copied summary count, a
producer-asserted equality boolean or a producer-asserted zero-write counter as
proof: the write-isolation proof is the builder/projection static check plus the
read-only SQLite connection, and equality is checked through deterministic
witnesses recorded by the production projection.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine.v2_element_binding import (  # noqa: E402
    AXIS_LABEL_SHAPE_DIGIT,
    AXIS_LABEL_SHAPE_LETTER,
    canonical_axis_label,
)

VERSION = "1.2.0"
AUTHORITY = "read_only_correspondence_not_admitted"
CONFIRMED = "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"
CANDIDATE = "CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW"
AMBIGUOUS = "AMBIGUOUS_OR_COMPETING_GRID_SYSTEM"
INSUFFICIENT = "INSUFFICIENT_EVIDENCE"
UNSUPPORTED = "UNSUPPORTED"
REQUIRED_NATIVE_FIELDS = ("project_number", "discipline", "drawing_number")
EQUALITY_WITNESS_VERSION = "1.0.0"
EQUALITY_WITNESS_NORMALIZATION = (
    "project:norm_identifier_v1|discipline:uppercase_whitespace_v1|"
    "drawing_identity:norm_identifier_v1"
)
EXPECTED_INDEPENDENT_SUPPORT = frozenset(
    {
        "relationship:shared_section_reference_context",
        "independent page-scoped native grid classification: source",
        "independent page-scoped native grid classification: target",
    }
)

Q11_READY = "READY_FOR_ENGINEER_SIGNOFF"
Q11_MORE = "REQUIRES_MORE_SOURCE_EVIDENCE"
Q11_AMBIGUOUS = "AMBIGUOUS_OR_COMPETING_EVIDENCE"
Q11_UNSUPPORTED = "UNSUPPORTED"
Q11_UNVERIFIED = "NOT VERIFIED"
Q11_UNRESOLVED_STATUSES = frozenset(
    {
        "ambiguous_geometry",
        "ambiguous_axis_identity",
        "insufficient_scale_evidence",
    }
)
Q11_READINESS_STATUSES = frozenset({Q11_READY, Q11_MORE, Q11_AMBIGUOUS, Q11_UNSUPPORTED})
GRID_SPAN_VALUE_TOLERANCE = 0.001


def _digest(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


class Checker:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.failures: list[str] = []

    def check(self, name: str, condition: bool, detail: Any = None) -> None:
        self.checks.append(
            {"check": name, "ok": bool(condition), "detail": detail}
        )
        if not condition:
            self.failures.append(name)


# ---------------------------------------------------------------------------
# Authority, axes and numeric invariants
# ---------------------------------------------------------------------------


def _authority_ok(value: Mapping[str, Any] | None) -> bool:
    if not isinstance(value, Mapping):
        return False
    origins = value.get("field_origins") or {}
    return bool(
        value.get("text_evidence_origin") == "native"
        and value.get("titleblock_evidence_origin") == "native"
        and value.get("ocr_only_titleblock_identity") is False
        and value.get("identity_agreement") in ("agree", "titleblock_only")
        and value.get("identity_ok") is True
        and value.get("identity_ambiguity_present") is False
        and value.get("identity_row_count") == 1
        and value.get("source_ok") is True
        and value.get("printed_identity_present") is True
        and value.get("printed_identity_problem") in (None, "")
        and value.get("discipline_valid") is True
        and value.get("discipline_problem") in (None, "")
        and value.get("project_value_count") == 1
        and value.get("project_ambiguous") is False
        and value.get("project_problem") in (None, "")
        and all(origins.get(field) == "native" for field in REQUIRED_NATIVE_FIELDS)
    )


def _page_authority_consistent(
    authority: Mapping[str, Any] | None, page: Mapping[str, Any] | None
) -> bool:
    """The system-level authority must be the same as the page-level authority."""
    if not isinstance(authority, Mapping) or not isinstance(page, Mapping):
        return False
    origins = authority.get("field_origins") or {}
    page_origins = page.get("field_origins") or {}
    comparisons = (
        ("text_evidence_origin", "text_evidence_origin"),
        ("titleblock_evidence_origin", "titleblock_evidence_origin"),
        ("ocr_only_titleblock_identity", "ocr_only_titleblock_identity"),
        ("identity_agreement", "identity_agreement"),
        ("identity_ok", "identity_ok"),
        ("identity_ambiguity_present", "identity_ambiguity_present"),
        ("identity_row_count", "identity_row_count"),
        ("source_ok", "source_ok"),
        ("printed_identity_present", "printed_identity_present"),
        ("printed_identity_problem", "printed_identity_problem"),
        ("project_value_count", "project_value_count"),
        ("project_ambiguous", "project_ambiguous"),
        ("project_problem", "project_problem"),
    )
    for authority_key, page_key in comparisons:
        if authority.get(authority_key) != page.get(page_key):
            return False
    if authority.get("discipline_valid") is not bool(
        page.get("discipline_problem") in (None, "") and page.get("discipline")
    ):
        return False
    if authority.get("discipline_problem") != page.get("discipline_problem"):
        return False
    for field in REQUIRED_NATIVE_FIELDS:
        if (origins.get(field) or "unknown") != (page_origins.get(field) or "unknown"):
            return False
    return True


def _system_records(
    systems: list[dict[str, Any]], source: str, target: str
) -> list[dict[str, Any]]:
    out = []
    for item in systems:
        if item.get("source_sheet") == source and item.get("target_sheet") == target:
            out.append(item)
        elif item.get("source_sheet") == target and item.get("target_sheet") == source:
            out.append(item)
    return out


def _find_system(
    systems: list[dict[str, Any]],
    source: str,
    target: str,
    orientation: str | None,
    edge: str | None,
    family: str | None,
) -> dict[str, Any] | None:
    for item in _system_records(systems, source, target):
        system = item.get("system") or {}
        if system.get("orientation") != orientation or system.get("edge") != edge:
            continue
        if family and system.get("family_key") != family:
            continue
        return item
    return None


def _page_wide_ambiguity(item: Mapping[str, Any]) -> bool:
    return bool(
        item.get("source_unresolved_page_wide")
        or item.get("target_unresolved_page_wide")
        or any(
            "unresolved axis-identity observation with no resolved axis pair"
            in str(conflict)
            for conflict in (item.get("conflicts") or ())
        )
    )


def _axis_ordinal(parsed: Any) -> int | None:
    if parsed.shape == AXIS_LABEL_SHAPE_LETTER:
        return ord(parsed.label) - ord("A") + 1
    if parsed.ordinal is not None:
        return int(parsed.ordinal)
    return None


def _axis_key(value: Any) -> tuple[str, str, int] | None:
    parsed = canonical_axis_label(value)
    if parsed is None:
        return None
    ordinal = _axis_ordinal(parsed)
    if ordinal is None:
        return None
    return (parsed.shape, parsed.family, ordinal)


def _axes_consecutive(left: Any, right: Any) -> bool:
    left_key = _axis_key(left)
    right_key = _axis_key(right)
    if left_key is None or right_key is None:
        return False
    return (
        left_key[0] == right_key[0]
        and left_key[1] == right_key[1]
        and right_key[2] - left_key[2] == 1
    )


def _labels_consecutive(labels: list[str]) -> bool:
    if len(labels) < 2:
        return False
    keys = [_axis_key(label) for label in labels]
    if any(key is None for key in keys):
        return False
    for left, right in zip(keys, keys[1:]):
        assert left is not None and right is not None
        if left[0] != right[0] or left[1] != right[1] or right[2] - left[2] != 1:
            return False
    return True


def _family_key_for_label(label: Any) -> str | None:
    parsed = canonical_axis_label(label)
    if parsed is None:
        return None
    if parsed.shape == "letter_digits":
        return f"L:{parsed.family}"
    if parsed.shape == AXIS_LABEL_SHAPE_LETTER:
        return "L:"
    if parsed.shape == AXIS_LABEL_SHAPE_DIGIT:
        return "N:"
    return f"?:{parsed.family}"


def _relative_difference(left: float, right: float) -> float:
    return abs(float(left) - float(right)) / max(abs(float(left)), abs(float(right)), 1.0)


def _grid_relative_error(printed: float, span: float) -> float:
    return abs(float(span) - float(printed)) / max(abs(float(printed)), 1.0)


def _numbers_equal(left: Any, right: Any, digits: int = 3) -> bool:
    try:
        return round(float(left), digits) == round(float(right), digits)
    except (TypeError, ValueError):
        return False


def _canonical_pair(value: Any) -> tuple[str, ...] | None:
    if not isinstance(value, (list, tuple)) or not value:
        return None
    return tuple(sorted(str(item) for item in value))


def _inspection_evidence_ok(
    evidence: Mapping[str, Any], pair: tuple[str, ...], value: float
) -> bool:
    """Independent conservative check of one validated-inspection record."""
    if evidence.get("relationship_basis") != "shared_section_reference_context":
        return False
    if not evidence.get("source_annotation_key") or not evidence.get(
        "target_annotation_key"
    ):
        return False
    for side in ("source", "target"):
        page_inspection = evidence.get(f"{side}_page_inspection")
        if not isinstance(page_inspection, Mapping):
            return False
        if not page_inspection.get("source_sha256_prefix"):
            return False
        if not page_inspection.get("render_sha256"):
            return False
        reading = evidence.get(f"{side}_manual_reading")
        if not isinstance(reading, Mapping):
            return False
        if _canonical_pair(reading.get("axis_pair")) != pair:
            return False
        if not _numbers_equal(reading.get("value_mm"), value, digits=3):
            return False
    return True


def _recompute_q11_readiness(
    item: Mapping[str, Any], page_ambiguous: set[str]
) -> tuple[str, list[str]]:
    """Recompute CORE-Q11 readiness from the authoritative Q11 record itself.

    This mirrors the committed Q11 decision rule conservatively. It does not
    read the copied ``readiness`` field it is checking.
    """
    source_obs = item.get("source_axis_labels") or []
    target_obs = item.get("target_axis_labels") or []
    if not source_obs or not target_obs:
        return Q11_UNVERIFIED, ["no confirmed observation on both sides"]
    pair = _canonical_pair(item.get("axis_pair") or ())
    if pair is None:
        return Q11_AMBIGUOUS, ["no resolved axis pair"]
    try:
        value = round(float(item.get("printed_value")), 3)
    except (TypeError, ValueError):
        return Q11_AMBIGUOUS, ["no usable printed value"]
    spans = list(item.get("source_grid_line_spans_mm") or ()) + list(
        item.get("target_grid_line_spans_mm") or ()
    )
    if not spans:
        return Q11_AMBIGUOUS, ["no native grid-line span"]
    for span in spans:
        try:
            span_value = float(span)
        except (TypeError, ValueError):
            return Q11_AMBIGUOUS, ["invalid native grid-line span"]
        if abs(span_value - value) / max(abs(value), abs(span_value), 1.0) > (
            GRID_SPAN_VALUE_TOLERANCE
        ):
            return Q11_AMBIGUOUS, ["printed value and native grid span disagree"]
    for side_labels in (source_obs, target_obs):
        if not any(_canonical_pair(labels) == pair for labels in side_labels):
            return Q11_AMBIGUOUS, ["axis pair not present on both sides"]
    if item.get("source_page") in page_ambiguous or item.get("target_page") in page_ambiguous:
        return Q11_AMBIGUOUS, ["page-wide unresolved axis identity"]
    for key in (
        "source_unresolved_page_observations",
        "target_unresolved_page_observations",
    ):
        for observation in item.get(key) or ():
            if not isinstance(observation, Mapping):
                continue
            if str(observation.get("status")) not in Q11_UNRESOLVED_STATUSES:
                continue
            observed_pair = _canonical_pair(observation.get("axis_pair") or ())
            if observed_pair is None or observed_pair == pair:
                return Q11_AMBIGUOUS, ["unresolved same-pair or page-wide reading"]
    evidence = item.get("inspection_evidence")
    if evidence:
        if not item.get("shared_section_context"):
            return Q11_MORE, ["inspection record without shared-context relationship"]
        if not isinstance(evidence, Mapping) or not _inspection_evidence_ok(
            evidence, pair, value
        ):
            return Q11_AMBIGUOUS, ["inspection evidence does not prove the reading"]
        return Q11_READY, []
    return Q11_MORE, ["no validated visual source-inspection record"]


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------


def _verify(
    package: Mapping[str, Any],
    summary: Mapping[str, Any],
    q11: Mapping[str, Any],
    q11_inputs: Mapping[str, Any],
    q11_summary: Mapping[str, Any] | None = None,
) -> Checker:
    checker = Checker()
    systems = list(package.get("systems") or ())
    page_pairs = list(package.get("page_pairs") or ())
    pages = package.get("pages") or {}

    checker.check(
        "version",
        package.get("summary", {}).get("version") == VERSION,
        package.get("summary", {}).get("version"),
    )
    checker.check(
        "authority",
        package.get("summary", {}).get("authority") == AUTHORITY,
        package.get("summary", {}).get("authority"),
    )
    checker.check(
        "systems_count",
        summary.get("systems_evaluated") == len(systems),
        (summary.get("systems_evaluated"), len(systems)),
    )
    checker.check(
        "page_pairs_count",
        summary.get("page_pairs_evaluated") == len(page_pairs),
        (summary.get("page_pairs_evaluated"), len(page_pairs)),
    )
    checker.check(
        "pages_count",
        summary.get("pages") == len(pages) == 44,
        (summary.get("pages"), len(pages)),
    )
    # The standalone summary is generated from the same object embedded in the
    # package. Any altered field in either copy is a contradiction.
    checker.check(
        "embedded_summary_equals_standalone",
        package.get("summary") == summary,
        "package.summary differs from the standalone summary JSON",
    )

    classification_counts = Counter(str(item.get("classification")) for item in systems)
    checker.check(
        "by_classification",
        dict(sorted(classification_counts.items()))
        == dict(sorted((summary.get("by_classification") or {}).items())),
        dict(sorted(classification_counts.items())),
    )
    pair_counts = Counter(str(item.get("classification")) for item in page_pairs)
    checker.check(
        "page_pairs_by_classification",
        dict(sorted(pair_counts.items()))
        == dict(sorted((summary.get("page_pairs_by_classification") or {}).items())),
        dict(sorted(pair_counts.items())),
    )
    checker.check(
        "confirmed_systems_count",
        summary.get("confirmed_systems")
        == classification_counts.get(CONFIRMED, 0),
        (summary.get("confirmed_systems"), classification_counts.get(CONFIRMED, 0)),
    )
    checker.check(
        "confirmed_page_pairs_count",
        summary.get("confirmed_page_pairs") == pair_counts.get(CONFIRMED, 0),
        (summary.get("confirmed_page_pairs"), pair_counts.get(CONFIRMED, 0)),
    )

    bad_authority = [
        item.get("source_sheet") for item in systems if item.get("authority") != AUTHORITY
    ]
    checker.check("all_systems_carry_authority", not bad_authority, bad_authority)
    bad_version = [
        item.get("source_sheet") for item in systems if item.get("version") != VERSION
    ]
    checker.check("all_systems_carry_version", not bad_version, bad_version)

    # Deterministic ordering and uniqueness are package-shape invariants.
    system_keys = [
        (
            item.get("source_sheet"),
            item.get("target_sheet"),
            (item.get("system") or {}).get("orientation"),
            (item.get("system") or {}).get("edge"),
            (item.get("system") or {}).get("family_key"),
        )
        for item in systems
    ]
    checker.check(
        "systems_deterministically_ordered",
        system_keys == sorted(system_keys),
        system_keys[:5],
    )
    checker.check(
        "no_duplicate_system_records",
        len(system_keys) == len(set(system_keys)),
        len(system_keys) - len(set(system_keys)),
    )
    pair_keys = [
        (item.get("source_sheet"), item.get("target_sheet")) for item in page_pairs
    ]
    checker.check(
        "page_pairs_deterministically_ordered",
        pair_keys == sorted(pair_keys),
        pair_keys[:5],
    )
    checker.check(
        "no_duplicate_page_pairs",
        len(pair_keys) == len(set(pair_keys)),
        len(pair_keys) - len(set(pair_keys)),
    )

    confirmed = [item for item in systems if item.get("classification") == CONFIRMED]
    for item in confirmed:
        label = f"{item.get('source_sheet')}->{item.get('target_sheet')}"
        authority = item.get("source_authority") or {}
        target_authority = item.get("target_authority") or {}
        source_page = pages.get(str(item.get("source_sheet"))) or {}
        target_page = pages.get(str(item.get("target_sheet"))) or {}
        checker.check(
            f"{label}:source_native_authority", _authority_ok(authority), authority
        )
        checker.check(
            f"{label}:target_native_authority",
            _authority_ok(target_authority),
            target_authority,
        )
        checker.check(
            f"{label}:source_ok", authority.get("source_ok") is True, authority.get("source_ok")
        )
        checker.check(
            f"{label}:target_ok",
            target_authority.get("source_ok") is True,
            target_authority.get("source_ok"),
        )
        checker.check(
            f"{label}:source_page_authority_consistency",
            _page_authority_consistent(authority, source_page),
            {"system": authority, "page": source_page},
        )
        checker.check(
            f"{label}:target_page_authority_consistency",
            _page_authority_consistent(target_authority, target_page),
            {"system": target_authority, "page": target_page},
        )
        checker.check(
            f"{label}:source_unresolved_empty",
            not item.get("source_unresolved_observations"),
            item.get("source_unresolved_observations"),
        )
        checker.check(
            f"{label}:target_unresolved_empty",
            not item.get("target_unresolved_observations"),
            item.get("target_unresolved_observations"),
        )
        checker.check(
            f"{label}:no_page_wide_ambiguity",
            not item.get("source_unresolved_page_wide")
            and not item.get("target_unresolved_page_wide"),
        )

        # --- W1: validate the actual span claims ---
        shared = list(item.get("shared_axis_labels") or ())
        system = item.get("system") or {}
        system_labels = list(system.get("labels") or ())
        matched = list(item.get("matched_spans") or ())
        measured = {
            frozenset(pair)
            for pair in (system.get("measured_spans") or ())
            if isinstance(pair, (list, tuple)) and len(pair) == 2
        }
        checker.check(
            f"{label}:shared_axes",
            len(shared) >= 3,
            len(shared),
        )
        checker.check(
            f"{label}:shared_axes_canonical_and_consecutive",
            _labels_consecutive(shared),
            shared,
        )
        checker.check(
            f"{label}:system_labels_canonical_and_consecutive",
            _labels_consecutive(system_labels),
            system_labels,
        )
        checker.check(
            f"{label}:system_labels_contain_shared_interval",
            set(shared) <= set(system_labels),
            {"shared": shared, "system": system_labels},
        )
        checker.check(
            f"{label}:orientation_and_edge_known",
            system.get("orientation") in ("H", "V")
            and system.get("edge") in ("top", "bottom", "left", "right"),
            (system.get("orientation"), system.get("edge")),
        )
        checker.check(
            f"{label}:system_family_key_consistent",
            bool(shared)
            and system.get("family_key") == _family_key_for_label(shared[0]),
            (system.get("family_key"), shared[:1]),
        )
        checker.check(
            f"{label}:shared_span_count",
            int(item.get("shared_span_count") or 0) == max(len(shared) - 1, 0),
            (item.get("shared_span_count"), len(shared)),
        )
        checker.check(
            f"{label}:matched_spans",
            len(matched) == int(item.get("shared_span_count") or 0),
            (len(matched), item.get("shared_span_count")),
        )
        expected_pairs = [
            (shared[index], shared[index + 1]) for index in range(len(shared) - 1)
        ]
        actual_pairs = [
            tuple(span.get("axis_pair") or ()) for span in matched
        ]
        checker.check(
            f"{label}:matched_axis_pairs_in_order",
            actual_pairs == expected_pairs,
            {"expected": expected_pairs, "actual": actual_pairs},
        )
        if actual_pairs == expected_pairs:
            for index, span in enumerate(matched):
                pair = expected_pairs[index]
                pair_label = "/".join(pair)
                checker.check(
                    f"{label}:{pair_label}:measured_span_present",
                    frozenset(pair) in measured,
                    [sorted(item) for item in sorted(measured, key=lambda value: sorted(value))],
                )
                checker.check(
                    f"{label}:{pair_label}:declared_value_equals_source_and_target",
                    _numbers_equal(span.get("printed_value"), span.get("source_printed_value"))
                    and _numbers_equal(
                        span.get("printed_value"), span.get("target_printed_value")
                    ),
                    (
                        span.get("printed_value"),
                        span.get("source_printed_value"),
                        span.get("target_printed_value"),
                    ),
                )
                checker.check(
                    f"{label}:{pair_label}:same_scale",
                    span.get("source_scale_denominator")
                    == span.get("target_scale_denominator")
                    and int(span.get("source_scale_denominator") or 0) > 0,
                    (
                        span.get("source_scale_denominator"),
                        span.get("target_scale_denominator"),
                    ),
                )
                source_span = span.get("source_grid_line_span_mm")
                target_span = span.get("target_grid_line_span_mm")
                printed = span.get("printed_value")
                checker.check(
                    f"{label}:{pair_label}:span_values_positive",
                    float(source_span or 0) > 0 and float(target_span or 0) > 0,
                    (source_span, target_span),
                )
                try:
                    expected_source_error = _grid_relative_error(printed, source_span)
                    expected_target_error = _grid_relative_error(printed, target_span)
                    expected_spacing = _relative_difference(source_span, target_span)
                except (TypeError, ValueError):
                    expected_source_error = expected_target_error = expected_spacing = None
                checker.check(
                    f"{label}:{pair_label}:source_grid_error_recomputed",
                    expected_source_error is not None
                    and abs(
                        float(span.get("source_grid_relative_error") or 0.0)
                        - expected_source_error
                    )
                    <= 1e-5,
                    (span.get("source_grid_relative_error"), expected_source_error),
                )
                checker.check(
                    f"{label}:{pair_label}:target_grid_error_recomputed",
                    expected_target_error is not None
                    and abs(
                        float(span.get("target_grid_relative_error") or 0.0)
                        - expected_target_error
                    )
                    <= 1e-5,
                    (span.get("target_grid_relative_error"), expected_target_error),
                )
                checker.check(
                    f"{label}:{pair_label}:spacing_difference_recomputed",
                    expected_spacing is not None
                    and abs(
                        float(span.get("spacing_relative_difference") or 0.0)
                        - expected_spacing
                    )
                    <= 1e-6,
                    (span.get("spacing_relative_difference"), expected_spacing),
                )
                checker.check(
                    f"{label}:{pair_label}:spacing_tolerance",
                    float(span.get("spacing_relative_difference") or 0.0)
                    <= GRID_SPAN_VALUE_TOLERANCE,
                    span.get("spacing_relative_difference"),
                )
                checker.check(
                    f"{label}:{pair_label}:source_grid_tolerance",
                    float(span.get("source_grid_relative_error") or 0.0)
                    <= GRID_SPAN_VALUE_TOLERANCE,
                    span.get("source_grid_relative_error"),
                )
                checker.check(
                    f"{label}:{pair_label}:target_grid_tolerance",
                    float(span.get("target_grid_relative_error") or 0.0)
                    <= GRID_SPAN_VALUE_TOLERANCE,
                    span.get("target_grid_relative_error"),
                )
                checker.check(
                    f"{label}:{pair_label}:coordinates_recorded",
                    isinstance(span.get("source_grid_line_coordinates"), (list, tuple))
                    and len(span.get("source_grid_line_coordinates") or ()) == 2
                    and isinstance(span.get("target_grid_line_coordinates"), (list, tuple))
                    and len(span.get("target_grid_line_coordinates") or ()) == 2,
                    (
                        span.get("source_grid_line_coordinates"),
                        span.get("target_grid_line_coordinates"),
                    ),
                )

        # Coordinate progression must be consistent for every matched span.
        source_signs = set()
        target_signs = set()
        for span in matched:
            for side, signs in (
                ("source", source_signs),
                ("target", target_signs),
            ):
                coords = span.get(f"{side}_grid_line_coordinates") or ()
                if len(coords) != 2:
                    continue
                delta = float(coords[1]) - float(coords[0])
                if abs(delta) <= 0:
                    signs.add(0)
                else:
                    signs.add(1 if delta > 0 else -1)
        checker.check(
            f"{label}:source_coordinate_progression_consistent",
            None not in source_signs and len(source_signs) == 1,
            sorted(source_signs),
        )
        checker.check(
            f"{label}:target_coordinate_progression_consistent",
            None not in target_signs and len(target_signs) == 1,
            sorted(target_signs),
        )
        checker.check(
            f"{label}:coordinate_progression_same_direction",
            source_signs == target_signs and source_signs not in ({0}, set()),
            {"source": sorted(source_signs), "target": sorted(target_signs)},
        )

        # --- shared-target evidence (W3/W4) --------------------------------
        relationship = item.get("relationship") or {}
        checker.check(
            f"{label}:shared_context",
            relationship.get("shared_section_context") is True,
        )
        checker.check(
            f"{label}:shared_target_positive",
            int(relationship.get("shared_target_page_count") or 0) > 0,
            relationship.get("shared_target_page_count"),
        )
        checker.check(
            f"{label}:shared_target_set_witness",
            bool(relationship.get("shared_target_set_witness")),
        )
        checker.check(
            f"{label}:shared_target_identifier_count_positive",
            int(relationship.get("shared_target_identifier_count") or 0) > 0,
            relationship.get("shared_target_identifier_count"),
        )
        checker.check(
            f"{label}:shared_target_identifier_set_witness",
            bool(relationship.get("shared_target_identifier_set_witness")),
        )
        checker.check(
            f"{label}:relationship_project_count",
            int(relationship.get("project_count") or 0) == 1,
            relationship.get("project_count"),
        )
        checker.check(
            f"{label}:relationship_discipline_count",
            int(relationship.get("discipline_count") or 0) == 1,
            relationship.get("discipline_count"),
        )

        # --- equality witnesses (W8) ---------------------------------------
        witnesses = item.get("equality_witnesses") or {}
        checker.check(
            f"{label}:equality_witness_version",
            witnesses.get("version") == EQUALITY_WITNESS_VERSION
            and witnesses.get("normalization") == EQUALITY_WITNESS_NORMALIZATION,
            (witnesses.get("version"), witnesses.get("normalization")),
        )
        project_witness = witnesses.get("project") or {}
        discipline_witness = witnesses.get("discipline") or {}
        drawing_witness = witnesses.get("drawing_identity") or {}
        project_sides = {
            project_witness.get("source"),
            project_witness.get("target"),
            project_witness.get("relationship"),
        }
        discipline_sides = {
            discipline_witness.get("source"),
            discipline_witness.get("target"),
            discipline_witness.get("relationship"),
        }
        checker.check(
            f"{label}:project_equality_witness",
            len(project_sides) == 1 and None not in project_sides,
            project_witness,
        )
        checker.check(
            f"{label}:discipline_equality_witness",
            len(discipline_sides) == 1 and None not in discipline_sides,
            discipline_witness,
        )
        checker.check(
            f"{label}:drawing_identity_witnesses_present",
            bool(drawing_witness.get("source")) and bool(drawing_witness.get("target")),
            drawing_witness,
        )
        distinct_from_witness = (
            bool(drawing_witness.get("source"))
            and bool(drawing_witness.get("target"))
            and drawing_witness.get("source") != drawing_witness.get("target")
        )
        checker.check(
            f"{label}:printed_identity_distinctness_recorded",
            isinstance(item.get("printed_drawing_identifiers_distinct"), bool),
            item.get("printed_drawing_identifiers_distinct"),
        )
        checker.check(
            f"{label}:printed_identity_distinctness_truthful",
            bool(item.get("printed_drawing_identifiers_distinct"))
            == distinct_from_witness,
            (
                item.get("printed_drawing_identifiers_distinct"),
                distinct_from_witness,
            ),
        )

        checker.check(
            f"{label}:single_source_project",
            int(item.get("source_project_count") or 0) == 1,
            item.get("source_project_count"),
        )
        checker.check(
            f"{label}:single_target_project",
            int(item.get("target_project_count") or 0) == 1,
            item.get("target_project_count"),
        )
        checker.check(
            f"{label}:source_project_not_ambiguous",
            not item.get("source_project_ambiguous"),
        )
        checker.check(
            f"{label}:target_project_not_ambiguous",
            not item.get("target_project_ambiguous"),
        )
        checker.check(
            f"{label}:source_project_problem",
            item.get("source_project_problem") in (None, ""),
            item.get("source_project_problem"),
        )
        checker.check(
            f"{label}:target_project_problem",
            item.get("target_project_problem") in (None, ""),
            item.get("target_project_problem"),
        )

        independent = list(item.get("independent_support") or ())
        checker.check(
            f"{label}:independent_support_allowed_categories",
            len(independent) == len(EXPECTED_INDEPENDENT_SUPPORT)
            and set(independent) == EXPECTED_INDEPENDENT_SUPPORT,
            independent,
        )
        checker.check(
            f"{label}:consistency_gates_present",
            bool(item.get("consistency_gates")),
            item.get("consistency_gates"),
        )
        expected = item.get("expected_source_check")
        if expected:
            if expected.get("supplied"):
                checker.check(
                    f"{label}:expected_source_supplied",
                    expected.get("source_expected") is True
                    and expected.get("target_expected") is True,
                    expected,
                )
                checker.check(
                    f"{label}:expected_source_matches",
                    expected.get("source_matches") is True
                    and expected.get("target_matches") is True,
                    expected,
                )
            else:
                checker.check(
                    f"{label}:expected_source_not_overclaimed",
                    expected.get("source_matches") is None
                    and expected.get("target_matches") is None,
                    expected,
                )
        checker.check(f"{label}:no_conflicts", not item.get("conflicts"), item.get("conflicts"))
        checker.check(
            f"{label}:no_refusals",
            not item.get("refusal_reasons"),
            item.get("refusal_reasons"),
        )
        checker.check(
            f"{label}:supporting_reason",
            bool(item.get("supporting_reasons")),
            item.get("supporting_reasons"),
        )
        checker.check(
            f"{label}:source_prefix",
            bool(item.get("source_source_sha256_prefix")),
        )
        checker.check(
            f"{label}:target_prefix",
            bool(item.get("target_source_sha256_prefix")),
        )

    for item in systems:
        classification = item.get("classification")
        label = f"{item.get('source_sheet')}->{item.get('target_sheet')}"
        if classification == AMBIGUOUS:
            checker.check(
                f"{label}:ambiguous_reason",
                bool(item.get("conflicts") or item.get("refusal_reasons")),
            )
        elif classification == INSUFFICIENT:
            checker.check(
                f"{label}:insufficient_reason",
                bool(item.get("refusal_reasons")),
            )
        elif classification == CANDIDATE:
            checker.check(
                f"{label}:candidate_limitation",
                bool(item.get("limitations")),
            )
        elif classification == CONFIRMED:
            pass
        else:
            checker.check(f"{label}:known_classification", classification in (UNSUPPORTED,))

    # --- CORE-Q11 reconciliation, independently recomputed -----------------
    q11_candidates = list(q11.get("relationship_candidates") or ())
    reconciliation = package.get("q11_reconciliation") or {}
    recon_records = list(reconciliation.get("records") or ())
    q11_by_key: dict[tuple, Mapping[str, Any]] = {}
    duplicate_q11: list[tuple] = []
    for item in q11_candidates:
        key = (
            str(item.get("source_page")),
            str(item.get("target_page")),
            tuple(str(value) for value in (item.get("axis_pair") or ())),
            item.get("orientation"),
            item.get("edge"),
        )
        if key in q11_by_key:
            duplicate_q11.append(key)
        q11_by_key[key] = item
    recon_by_key: dict[tuple, Mapping[str, Any]] = {}
    duplicate_recon: list[tuple] = []
    for item in recon_records:
        key = (
            str(item.get("source_page")),
            str(item.get("target_page")),
            tuple(str(value) for value in (item.get("axis_pair") or ())),
            item.get("orientation"),
            item.get("edge"),
        )
        if key in recon_by_key:
            duplicate_recon.append(key)
        recon_by_key[key] = item

    page_ambiguous = set(
        (q11.get("summary") or {}).get("page_ambiguous_sheets") or ()
    ) | set((q11_summary or {}).get("page_ambiguous_sheets") or ())
    q11_authoritative_counts: Counter[str] = Counter()
    q11_recomputed_counts: Counter[str] = Counter()
    q11_readiness_supported: list[Any] = []
    for key, item in q11_by_key.items():
        declared = str(item.get("readiness") or "")
        recomputed, reasons = _recompute_q11_readiness(item, page_ambiguous)
        q11_authoritative_counts[declared] += 1
        q11_recomputed_counts[recomputed] += 1
        if declared != recomputed:
            q11_readiness_supported.append(
                {
                    "key": "|".join((key[0], key[1], "/".join(key[2]), str(key[3]), str(key[4]))),
                    "declared": declared,
                    "recomputed": recomputed,
                    "reasons": reasons,
                }
            )
    checker.check(
        "q11_candidate_count",
        reconciliation.get("q11_relationship_candidates") == len(q11_candidates),
        (reconciliation.get("q11_relationship_candidates"), len(q11_candidates)),
    )
    checker.check(
        "q11_mapped_count",
        reconciliation.get("mapped") == len(recon_records),
        (reconciliation.get("mapped"), len(recon_records)),
    )
    checker.check(
        "q11_unmapped",
        not reconciliation.get("unmapped"),
        len(reconciliation.get("unmapped") or ()),
    )
    checker.check("q11_no_duplicate_candidates", not duplicate_q11, len(duplicate_q11))
    checker.check("q11_no_duplicate_reconciliation", not duplicate_recon, len(duplicate_recon))
    checker.check(
        "q11_every_readiness_supported_by_record",
        not q11_readiness_supported,
        q11_readiness_supported[:5],
    )
    checker.check(
        "q11_declared_counts_match_recomputed",
        q11_authoritative_counts == q11_recomputed_counts,
        {
            "declared": dict(q11_authoritative_counts),
            "recomputed": dict(q11_recomputed_counts),
        },
    )
    q11_declared_summary = (q11.get("summary") or {}).get("relationship_readiness") or {}
    checker.check(
        "q11_source_summary_counts_consistent",
        {key: int(value) for key, value in q11_declared_summary.items()}
        == dict(q11_authoritative_counts),
        (q11_declared_summary, dict(q11_authoritative_counts)),
    )
    if q11_summary is not None:
        standalone_q11 = q11_summary.get("relationship_readiness") or {}
        checker.check(
            "q11_standalone_summary_counts_consistent",
            {key: int(value) for key, value in standalone_q11.items()}
            == dict(q11_authoritative_counts),
            (standalone_q11, dict(q11_authoritative_counts)),
        )

    missing_keys = sorted(set(q11_by_key) - set(recon_by_key))
    extra_keys = sorted(set(recon_by_key) - set(q11_by_key))
    checker.check("q11_every_candidate_mapped", not missing_keys, missing_keys[:5])
    checker.check("q11_no_extra_reconciliation", not extra_keys, extra_keys[:5])
    unmapped_keys = {
        (
            str(item.get("source_page")),
            str(item.get("target_page")),
            tuple(str(value) for value in (item.get("axis_pair") or ())),
            item.get("orientation"),
            item.get("edge"),
        )
        for item in (reconciliation.get("unmapped") or ())
        if isinstance(item, Mapping)
    }
    checker.check(
        "q11_unmapped_accounting",
        unmapped_keys == set(q11_by_key) - set(recon_by_key),
        sorted(unmapped_keys)[:5],
    )
    checker.check(
        "q11_mapped_plus_unmapped_total",
        len(recon_records) + len(unmapped_keys)
        == len(q11_candidates)
        == reconciliation.get("q11_relationship_candidates"),
        (
            len(recon_records),
            len(unmapped_keys),
            len(q11_candidates),
            reconciliation.get("q11_relationship_candidates"),
        ),
    )

    recon_authoritative_counts: Counter[tuple[str, str]] = Counter()
    recon_records_supported: list[Any] = []
    for key, record in recon_by_key.items():
        q11_item = q11_by_key.get(key)
        if q11_item is None:
            continue
        source_readiness = str(q11_item.get("readiness") or "")
        if str(record.get("q11_readiness") or "") != source_readiness:
            recon_records_supported.append(
                {
                    "key": "|".join((key[0], key[1], "/".join(key[2]), str(key[3]), str(key[4]))),
                    "record_readiness": record.get("q11_readiness"),
                    "source_readiness": source_readiness,
                }
            )
        recon_authoritative_counts[
            (source_readiness, str(record.get("q12_classification")))
        ] += 1
        axis_pair = {str(value) for value in (q11_item.get("axis_pair") or ())}
        system = _find_system(
            systems,
            key[0],
            key[1],
            q11_item.get("orientation"),
            q11_item.get("edge"),
            record.get("q12_system", {}).get("family_key"),
        )
        label = "|".join(
            (
                key[0],
                key[1],
                "/".join(sorted(axis_pair)),
                str(q11_item.get("orientation")),
                str(q11_item.get("edge")),
            )
        )
        checker.check(
            f"q11:{label}:system_present",
            system is not None,
            record.get("q12_system"),
        )
        if system is None:
            continue
        checker.check(
            f"q11:{label}:classification_matches_system",
            system.get("classification") == record.get("q12_classification"),
            (system.get("classification"), record.get("q12_classification")),
        )
        checker.check(
            f"q11:{label}:printed_value_matches",
            record.get("printed_value") == q11_item.get("printed_value"),
            (record.get("printed_value"), q11_item.get("printed_value")),
        )
        if source_readiness == Q11_AMBIGUOUS:
            checker.check(
                f"q11:{label}:ambiguous_maps_only_to_ambiguous",
                record.get("q12_classification") == AMBIGUOUS,
                record.get("q12_classification"),
            )
            checker.check(
                f"q11:{label}:ambiguous_page_wide_recorded",
                _page_wide_ambiguity(system),
                system.get("conflicts"),
            )
        else:
            contained = axis_pair <= set(system.get("shared_axis_labels") or ())
            checker.check(
                f"q11:{label}:axis_pair_contained_in_q12_interval",
                contained,
                (sorted(axis_pair), system.get("shared_axis_labels")),
            )
            checker.check(
                f"q11:{label}:producer_containment_flag_truthful",
                bool(record.get("q12_axis_pair_contained")) == contained,
                (record.get("q12_axis_pair_contained"), contained),
            )
    checker.check(
        "q11_reconciliation_records_match_source_readiness",
        not recon_records_supported,
        recon_records_supported[:5],
    )

    package_counts = Counter(
        (str(item.get("q11_readiness")), str(item.get("q12_classification")))
        for item in recon_records
    )
    embedded_counts = Counter(
        {
            (item.get("q11_readiness"), item.get("q12_classification")): int(
                item.get("count") or 0
            )
            for item in (reconciliation.get("counts") or ())
        }
    )
    package_summary_counts = Counter(
        {
            (item.get("q11_readiness"), item.get("q12_classification")): int(
                item.get("count") or 0
            )
            for item in (
                (package.get("summary", {}).get("q11_reconciliation") or {}).get("counts")
                or ()
            )
        }
    )
    standalone_summary_counts = Counter(
        {
            (item.get("q11_readiness"), item.get("q12_classification")): int(
                item.get("count") or 0
            )
            for item in (
                (summary.get("q11_reconciliation") or {}).get("counts") or ()
            )
        }
    )
    checker.check(
        "q11_reconciliation_counts_derive_from_source",
        recon_authoritative_counts == package_counts,
        {
            "source": {
                f"{key[0]}|{key[1]}": value
                for key, value in recon_authoritative_counts.items()
            },
            "package": {
                f"{key[0]}|{key[1]}": value for key, value in package_counts.items()
            },
        },
    )
    checker.check(
        "q11_reconciliation_counts_recomputed",
        package_counts == embedded_counts == package_summary_counts
        == standalone_summary_counts,
        {
            "package_records": {
                f"{key[0]}|{key[1]}": value for key, value in package_counts.items()
            },
            "embedded": {
                f"{key[0]}|{key[1]}": value for key, value in embedded_counts.items()
            },
            "package_summary": {
                f"{key[0]}|{key[1]}": value
                for key, value in package_summary_counts.items()
            },
            "standalone_summary": {
                f"{key[0]}|{key[1]}": value
                for key, value in standalone_summary_counts.items()
            },
        },
    )
    checker.check(
        "q11_reconciliation_total",
        sum(recon_authoritative_counts.values()) == len(q11_candidates),
        (sum(recon_authoritative_counts.values()), len(q11_candidates)),
    )
    for container, name in (
        (reconciliation, "package_reconciliation"),
        (package.get("summary", {}).get("q11_reconciliation") or {}, "package_summary"),
        (summary.get("q11_reconciliation") or {}, "standalone_summary"),
    ):
        checker.check(
            f"q11_{name}_candidate_count",
            container.get("q11_relationship_candidates") == len(q11_candidates),
            (container.get("q11_relationship_candidates"), len(q11_candidates)),
        )
        checker.check(
            f"q11_{name}_mapped_count",
            container.get("mapped") == len(recon_records),
            (container.get("mapped"), len(recon_records)),
        )
        checker.check(
            f"q11_{name}_unmapped_count",
            int(container.get("unmapped_count") or 0) == len(unmapped_keys),
            (container.get("unmapped_count"), len(unmapped_keys)),
        )

    # --- Source provenance and freshness scope ------------------------------
    source = package.get("summary", {}).get("source") or {}
    q11_source = q11.get("summary", {}).get("source") or {}
    q11_hashes = sorted(
        str(value) for value in (q11_inputs.get("fresh", {}).get("source_hashes") or ())
    )
    checker.check(
        "source_manifest_digest",
        source.get("source_manifest_digest") == q11_source.get("source_manifest_digest"),
        (source.get("source_manifest_digest"), q11_source.get("source_manifest_digest")),
    )
    checker.check(
        "source_hashes_match_q11",
        source.get("source_hashes_sha256") == _digest("source-hashes", *q11_hashes),
        (source.get("source_hashes_sha256"), _digest("source-hashes", *q11_hashes)),
    )
    checker.check(
        "source_file_count",
        source.get("source_file_count") == len(q11_hashes),
        (source.get("source_file_count"), len(q11_hashes)),
    )
    q11_pages = q11.get("pages") or {}
    page_source_mismatches = []
    for sheet, page in pages.items():
        q11_page = q11_pages.get(sheet)
        if not isinstance(q11_page, Mapping):
            continue
        if page.get("source_sha256_prefix") != q11_page.get("source_sha256_prefix"):
            page_source_mismatches.append(
                (
                    sheet,
                    page.get("source_sha256_prefix"),
                    q11_page.get("source_sha256_prefix"),
                )
            )
    checker.check(
        "page_source_prefixes_match_q11",
        not page_source_mismatches,
        page_source_mismatches[:5],
    )
    if source.get("expected_source_set_supplied"):
        checker.check(
            "source_expected_set_digest",
            source.get("expected_source_set_digest")
            == _digest("expected-source-set", *q11_hashes),
            source.get("expected_source_set_digest"),
        )
        checker.check(
            "source_set_agreement",
            source.get("source_set_agreement") is True,
            source.get("source_set_agreement"),
        )
        checker.check(
            "source_set_no_missing",
            source.get("source_set_missing_count") == 0,
            source.get("source_set_missing_count"),
        )
        checker.check(
            "source_set_no_unexpected",
            source.get("source_set_unexpected_count") == 0,
            source.get("source_set_unexpected_count"),
        )
        checker.check(
            "source_freshness_scope_truthful",
            source.get("current_on_disk_source_verified") is False
            and "not_on_disk" in str(source.get("source_freshness_scope") or ""),
            (
                source.get("current_on_disk_source_verified"),
                source.get("source_freshness_scope"),
            ),
        )
    else:
        checker.check(
            "source_freshness_scope_truthful",
            source.get("current_on_disk_source_verified") is False,
            source.get("source_freshness_scope"),
        )

    # --- Static write-isolation checks -------------------------------------
    here = Path(__file__).resolve()
    builder = here.with_name("build_correspondence_package.py")
    engine_module = (
        here.parents[3]
        / "bim_review_engine"
        / "bim_engine"
        / "grid_correspondence.py"
    )
    if builder.exists():
        builder_text = builder.read_text(encoding="utf-8")
        checker.check(
            "builder_read_only_connection",
            "mode=ro" in builder_text,
            "builder opens SQLite with mode=ro",
        )
        checker.check(
            "builder_has_no_write_sql",
            not re.search(r"\b(INSERT\s+INTO|UPDATE\s+\w|DELETE\s+FROM)\b", builder_text),
            "no write SQL in builder",
        )
    if engine_module.exists():
        engine_text = engine_module.read_text(encoding="utf-8")
        checker.check(
            "projection_has_no_write_sql",
            not re.search(r"\b(INSERT\s+INTO|UPDATE\s+\w|DELETE\s+FROM)\b", engine_text),
            "no write SQL in projection",
        )

    # --- Confidentiality ----------------------------------------------------
    forbidden = ("C50.", "17184", "AÐALGATA", "A�ALGATA")
    serialized = json.dumps(package, ensure_ascii=False)
    checker.check(
        "no_raw_drawing_identifiers",
        not any(token in serialized for token in forbidden),
        [token for token in forbidden if token in serialized],
    )
    forbidden_keys = {"rel_path", "full_identifier", "identifier", "normalized_identifier"}
    present_keys = set()
    for page in pages.values():
        present_keys.update(forbidden_keys & set(page or ()))
    for system in systems:
        present_keys.update(forbidden_keys & set(system or ()))
    checker.check("no_raw_identifier_keys", not present_keys, sorted(present_keys))

    return checker


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--q11", required=True)
    parser.add_argument("--q11-inputs", required=True)
    parser.add_argument("--q11-summary")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    package = json.loads(Path(args.package).read_text(encoding="utf-8"))
    summary = json.loads(Path(args.summary).read_text(encoding="utf-8"))
    q11 = json.loads(Path(args.q11).read_text(encoding="utf-8"))
    q11_inputs = json.loads(Path(args.q11_inputs).read_text(encoding="utf-8"))
    q11_summary = (
        json.loads(Path(args.q11_summary).read_text(encoding="utf-8"))
        if args.q11_summary
        else None
    )
    checker = _verify(package, summary, q11, q11_inputs, q11_summary)
    payload = {
        "version": VERSION,
        "scope": "CORE-Q12 correspondence-package invariants",
        "checks": checker.checks,
        "failure_count": len(checker.failures),
        "failures": checker.failures,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {"failure_count": len(checker.failures), "failures": checker.failures},
            indent=1,
        )
    )
    return 1 if checker.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
