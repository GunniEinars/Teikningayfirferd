"""EV-13A — DEV-only probe: why does the OCR identity authority refuse a labelled title block?

Read-only diagnosis. This tool imports ``bim_engine`` and the synthetic Stage 3 test
fixtures, runs the ordinary indexing pipeline on disposable ``%TEMP%`` data, and writes
counts, booleans, closed-list reason classes and label/value geometry only. It never
prints or persists recognised text, identifiers, titles or file names, never changes a
production file, a policy, a test or a version, and is imported by no ``bim_engine``
module.

Usage (from ``bim_review_engine``, OCR interpreter for the real-OCR cases)::

    ..\\.venv-ocr\\Scripts\\python.exe tools\\ocr_identity_probe.py --output-dir "%TEMP%\\kilo\\EV-13A\\run1"
    python tools\\ocr_identity_probe.py --output-dir ... --cases verkis_merged_label

Outputs:
  * ``results_13a.json`` — deterministic aggregate record (counts/booleans/classes only);
  * ``cases_13a.tsv``   — one row per case with the same structural detail.

The synthetic fixtures are the ones the named tests build; the tool reproduces each case
without editing or re-marking the test. Cases that share one fixture and one pipeline run
(a parametrised duplicate or a test-local toggle) are recorded against the shared run and
say so explicitly.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

PROBE_VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine.drawing_identity import (  # noqa: E402
    extract_titleblock,
    normalize_for_matching,
)
from bim_engine.profiles import (  # noqa: E402
    GENERIC_TITLEBLOCK_LABELS,
    PROFILES,
    get_profile,
    titleblock_label_lookup,
)
from bim_engine.titleblock import label_key  # noqa: E402
from bim_engine.textgroups import orientation_key, oriented_bounds  # noqa: E402

# Closed-list reason classes (the phase's step-2 vocabulary).
REASON_CLASSES = (
    "label_not_detected",
    "label_detected_not_adjacent",
    "value_split_across_observations",
    "multiple_admitted_candidates",
    "field_context_missing",
    "confidence_below_bar",
    "other",
)

# The 12 failing Stage 3 tests under ``.venv-ocr`` plus the strict-xfail Verkis fixture.
# ``run_key`` names the single pipeline run that produces the evidence; duplicate test ids
# (parametrisation, shared fixture, test-local toggle) point at the same run.
CASES: tuple[dict[str, Any], ...] = (
    {
        "case_id": "stage3_raster_a3",
        "run_key": "stage3_raster_a3",
        "test_ids": ("test_real_raster_a3_titleblock_is_read",),
        "fixture": "raster_text_full_page",
        "builder": "raster_text",
        "builder_args": {"number": "A-101"},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 200,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_large_a1",
        "run_key": "stage3_large_a1",
        "test_ids": ("test_real_large_raster_page_is_read[2384.0-1684.0-150-A1]",),
        "fixture": "raster_text_full_page",
        "builder": "raster_text",
        "builder_args": {
            "number": "S-201",
            "page_w_pt": 2384.0,
            "page_h_pt": 1684.0,
            "dpi": 150,
        },
        "page_w": 2384.0,
        "page_h": 1684.0,
        "dpi": 150,
        "printed_identifier": "S-201",
    },
    {
        "case_id": "stage3_large_a0",
        "run_key": "stage3_large_a0",
        "test_ids": ("test_real_large_raster_page_is_read[3370.0-2384.0-120-A0]",),
        "fixture": "raster_text_full_page",
        "builder": "raster_text",
        "builder_args": {
            "number": "S-201",
            "page_w_pt": 3370.0,
            "page_h_pt": 2384.0,
            "dpi": 120,
        },
        "page_w": 3370.0,
        "page_h": 2384.0,
        "dpi": 120,
        "printed_identifier": "S-201",
    },
    {
        "case_id": "stage3_long_identifier",
        "run_key": "stage3_long_identifier",
        "test_ids": ("test_real_long_identifier_is_read",),
        "fixture": "raster_text_full_page",
        "builder": "raster_text",
        "builder_args": {"number": "PRJ-2026-STR-DWG-1042"},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 200,
        "printed_identifier": "PRJ-2026-STR-DWG-1042",
    },
    {
        "case_id": "stage3_icelandic_label",
        "run_key": "stage3_icelandic_label",
        "test_ids": ("test_real_icelandic_titleblock_label_is_read",),
        "fixture": "raster_text_full_page",
        "builder": "raster_text",
        "builder_args": {
            "number": "A-101",
            "label_number": "TEIKNING NR.",
            "label_revision": "\u00datg\u00e1fa",
            "label_scale": "M\u00e6likvar\u00f0i",
        },
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 200,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_rotated_90",
        "run_key": "stage3_rotated_90",
        "test_ids": (
            "test_real_rotated_raster_titleblock_recovers_identity[90]",
            "test_real_rotated_region_and_line_provenance",
        ),
        "fixture": "rotated_raster_full_page",
        "builder": "rotated",
        "builder_args": {"rotation": 90},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 150,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_rotated_270",
        "run_key": "stage3_rotated_270",
        "test_ids": ("test_real_rotated_raster_titleblock_recovers_identity[270]",),
        "fixture": "rotated_raster_full_page",
        "builder": "rotated",
        "builder_args": {"rotation": 270},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 150,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_skewed",
        "run_key": "stage3_skewed",
        "test_ids": ("test_real_skewed_raster_titleblock_recovers_identity",),
        "fixture": "skewed_raster_full_page",
        "builder": "skewed",
        "builder_args": {"degrees": 5.0},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 150,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_mixed_rotated",
        "run_key": "stage3_mixed_rotated",
        "test_ids": ("test_real_mixed_native_and_rotated_scanned_titleblock",),
        "fixture": "mixed_native_plus_rotated_scan",
        "builder": "mixed_rotated",
        "builder_args": {"rotation": 90},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 150,
        "printed_identifier": "A-101",
    },
    {
        "case_id": "stage3_deskew",
        "run_key": "stage3_deskew",
        "test_ids": (
            "test_real_degraded_fixture_records_deskew_provenance_or_the_limitation",
            "test_real_deskew_disabled_still_reads_the_degraded_fixture",
        ),
        "fixture": "degraded_skewed_raster",
        "builder": "deskew",
        "builder_args": {"degrees": 5.0},
        "page_w": 842.0,
        "page_h": 1191.0,
        "dpi": 150,
        "printed_identifier": "A-101",
        "shared_run_note": (
            "second test id disables the deskew fallback in the test; the enabled run "
            "records deskew_attempts, so both ids are reported against one observation"
        ),
    },
    {
        "case_id": "verkis_merged_label",
        "run_key": "verkis_merged_label",
        "test_ids": (
            "test_merged_ocr_verkis_label_recovers_project_metadata (strict xfail)",
        ),
        "fixture": "synthetic_verkis_ocr_spans",
        "builder": "verkis",
        "builder_args": {},
        "page_w": 2384.0,
        "page_h": 1684.0,
        "dpi": 0,
        "printed_identifier": "C50.030",
    },
)

_COMPACT_RE = re.compile(r"[^0-9A-Za-z]+")

# Only these record fields may reach the JSON/TSV. The allowlist is the privacy
# boundary: a future edit that adds raw text, an identifier or a page name cannot
# leak it into a report or a committed snapshot.
PUBLIC_FIELDS: tuple[str, ...] = (
    "case_id",
    "test_ids",
    "fixture",
    "page_class",
    "identity_present",
    "identifier_authority",
    "authority_reason_mentions",
    "qualification_status",
    "qualification_checks",
    "failed_checks",
    "titleblock_candidate_present",
    "winning_sources",
    "hypotheses_total",
    "hypotheses_admitted",
    "hypotheses_rejected",
    "identity_mean_confidence",
    "other_role_mean_confidence",
    "identity_orientation_classes",
    "label_value_reading_gap_pt",
    "label_value_row_delta_label_heights",
    "label_value_same_row",
    "label_value_pair_present",
    "label_value_labels_between",
    "page_pair_read_in_observations",
    "printed_value_complete_in_observations",
    "value_fragment_observations",
    "value_split_exact_reconstruction",
    "drawing_number_label_slot_observations",
    "regions_by_role",
    "titleblock_prior_x_fraction",
    "deskew_attempts",
    "identity_runs",
    "observations",
    "title_block_observations",
    "body_observations",
    "drawing_label_runs",
    "merged_label_run",
    "label_token_in_identity_runs",
    "label_token_in_observations",
    "printed_value_in_identity_runs",
    "printed_value_in_observations",
    "identity_text_fragment_rows",
    "complete_reading_in_other_role",
    "reason_class",
    "structural_detail",
    "classification",
    "probe_version",
    "authority_contract_version",
    "shared_run_note",
)


def _public_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Keep only allowlisted, non-text record fields."""

    return {
        key: record[key]
        for key in PUBLIC_FIELDS
        if key in record and not isinstance(record[key], (bytes, bytearray))
    }



def _compact(value: str | None) -> str:
    """Comparison-only compaction; never printed or persisted."""

    return _COMPACT_RE.sub("", value or "").upper()


def _label_variants(profile_name: str) -> set[str]:
    variants: set[str] = set()
    for key, values in GENERIC_TITLEBLOCK_LABELS.items():
        if key in ("drawing_number", "drawing_label"):
            variants.update(values)
    profile = PROFILES.get(profile_name)
    if profile is not None:
        for key, values in profile.titleblock_labels.items():
            if key in ("drawing_number", "drawing_label"):
                variants.update(values)
    return {_compact(value) for value in variants if _compact(value)}


def _contains_label(value: str, variants: Iterable[str]) -> bool:
    compact = _compact(value)
    return bool(compact) and any(variant and variant in compact for variant in variants)


def _text_contains(value: str | None, needle: str) -> bool:
    compact = _compact(value)
    target = _compact(needle)
    return bool(target) and target in compact


def _is_fragment(fragment: str | None, complete: str | None) -> bool:
    """True when *fragment* is a strict suffix/prefix of *complete* (left/right clip)."""

    a = _compact(fragment)
    b = _compact(complete)
    if not a or not b or a == b:
        return False
    return b.endswith(a) or b.startswith(a)


def _band_overlaps(box: Sequence[float], other: Sequence[float]) -> bool:
    return not (float(other[3]) < float(box[1]) or float(other[1]) > float(box[3]))


def binding_facts(
    runs: Sequence[Any],
    observations: Sequence[Any],
    *,
    profile_name: str,
    printed_identifier: str,
) -> dict[str, Any]:
    """Structural facts about whether a printed label/value pair reached the identity path.

    ``runs`` are the identity-evidence runs (``TextRun``-like) and ``observations`` are all
    OCR observations for the page (``OcrObservation``-like). Only counts, booleans and
    geometry leave this function.
    """

    variants = _label_variants(profile_name)
    lookup = titleblock_label_lookup(get_profile(profile_name))
    labelled = [
        (run, label_key(str(run.text).strip(), lookup)) for run in runs
    ]
    standalone_labels = [
        (run, key) for run, key in labelled if key in ("drawing_number", "drawing_label")
    ]
    merged_label_run = any(
        key is None and _contains_label(str(run.text), variants)
        for run, key in labelled
    )
    label_token_in_runs = any(_contains_label(str(run.text), variants) for run in runs)
    value_in_runs = any(
        _text_contains(str(run.text), printed_identifier) for run in runs
    )
    label_token_in_observations = any(
        _contains_label(str(obs.raw_text), variants) for obs in observations
    )
    value_in_observations = any(
        _text_contains(str(obs.raw_text), printed_identifier) for obs in observations
    )
    # A row read twice with different roles: the identity-role text is a strict fragment
    # of a longer same-band reading in another role (typically body tiles).
    fragment_rows = 0
    complete_other_role = 0
    for run in runs:
        box = (float(run.x0), float(run.y0), float(run.x1), float(run.y1))
        run_text = str(run.text)
        if not _compact(run_text):
            continue
        for obs in observations:
            if str(getattr(obs, "role", "")) == "title_block":
                continue
            if not _band_overlaps(box, obs.bbox):
                continue
            obs_text = str(obs.raw_text)
            if _compact(obs_text) == _compact(run_text):
                continue
            if _is_fragment(run_text, obs_text):
                fragment_rows += 1
            if _compact(run_text) in _compact(obs_text) and len(
                _compact(obs_text)
            ) > len(_compact(run_text)):
                complete_other_role += 1
    identity_confidences = [
        float(run.ocr_confidence)
        for run in runs
        if getattr(run, "ocr_confidence", None) is not None
    ]
    other_confidences = [
        float(getattr(obs, "confidence", 0.0))
        for obs in observations
        if str(getattr(obs, "role", "")) != "title_block"
    ]
    orientation_classes: dict[str, int] = {}
    for run in runs:
        key = str(
            orientation_key(
                getattr(run, "direction_x", 1.0), getattr(run, "direction_y", 0.0)
            )
        )
        orientation_classes[key] = orientation_classes.get(key, 0) + 1
    value_runs = [
        run for run in runs if _text_contains(str(run.text), printed_identifier)
    ]
    best_pair = None
    for label_run, _key in standalone_labels:
        label_orientation = orientation_key(
            getattr(label_run, "direction_x", 1.0),
            getattr(label_run, "direction_y", 0.0),
        )
        lu0, lu1, ld0, ld1 = oriented_bounds(
            (
                float(label_run.x0),
                float(label_run.y0),
                float(label_run.x1),
                float(label_run.y1),
            ),
            label_orientation,
        )
        label_height = max(1.0, ld1 - ld0)
        for value_run in value_runs:
            if orientation_key(
                getattr(value_run, "direction_x", 1.0),
                getattr(value_run, "direction_y", 0.0),
            ) != label_orientation:
                continue
            vu0, _vu1, vd0, vd1 = oriented_bounds(
                (
                    float(value_run.x0),
                    float(value_run.y0),
                    float(value_run.x1),
                    float(value_run.y1),
                ),
                label_orientation,
            )
            row_delta = ((vd0 + vd1) / 2.0 - (ld0 + ld1) / 2.0) / label_height
            between = 0
            for other, other_key in labelled:
                if other is label_run or other_key is None:
                    continue
                other_orientation = orientation_key(
                    getattr(other, "direction_x", 1.0),
                    getattr(other, "direction_y", 0.0),
                )
                if other_orientation != label_orientation:
                    continue
                ou0, _ou1, od0, od1 = oriented_bounds(
                    (
                        float(other.x0),
                        float(other.y0),
                        float(other.x1),
                        float(other.y1),
                    ),
                    label_orientation,
                )
                other_row_delta = (
                    (od0 + od1) / 2.0 - (ld0 + ld1) / 2.0
                ) / label_height
                if abs(other_row_delta) <= 0.5 and lu1 - 2.0 <= ou0 < vu0:
                    between += 1
            pair = {
                "reading_gap": round(vu0 - lu1, 1),
                "row_delta": round(row_delta, 2),
                "same_row": abs(row_delta) <= 0.5,
                "labels_between": between,
            }
            if best_pair is None or abs(pair["row_delta"]) < abs(
                best_pair["row_delta"]
            ):
                best_pair = pair
    target = _compact(printed_identifier)
    value_complete = any(_compact(str(obs.raw_text)) == target for obs in observations)
    fragments = [
        _compact(str(obs.raw_text))
        for obs in observations
        if _compact(str(obs.raw_text))
        and _compact(str(obs.raw_text)) != target
        and (
            _compact(str(obs.raw_text)) in target
            or target in _compact(str(obs.raw_text))
        )
    ]
    split_exact = any(
        first + second == target or second + first == target
        for index, first in enumerate(fragments)
        for other_index, second in enumerate(fragments)
        if index != other_index
    )
    return {
        "identity_runs": len(runs),
        "observations": len(observations),
        "title_block_observations": sum(
            1 for obs in observations if str(getattr(obs, "role", "")) == "title_block"
        ),
        "body_observations": sum(
            1 for obs in observations if str(getattr(obs, "role", "")) == "body"
        ),
        "drawing_label_runs": len(standalone_labels),
        "merged_label_run": bool(merged_label_run),
        "label_token_in_identity_runs": bool(label_token_in_runs),
        "label_token_in_observations": bool(label_token_in_observations),
        "printed_value_in_identity_runs": bool(value_in_runs),
        "printed_value_in_observations": bool(value_in_observations),
        "identity_text_fragment_rows": fragment_rows,
        "complete_reading_in_other_role": complete_other_role,
        "identity_mean_confidence": (
            round(sum(identity_confidences) / len(identity_confidences), 3)
            if identity_confidences
            else None
        ),
        "other_role_mean_confidence": (
            round(sum(other_confidences) / len(other_confidences), 3)
            if other_confidences
            else None
        ),
        "identity_orientation_classes": dict(sorted(orientation_classes.items())),
        "label_value_pair_present": best_pair is not None,
        "label_value_reading_gap_pt": (
            best_pair["reading_gap"] if best_pair is not None else None
        ),
        "label_value_row_delta_label_heights": (
            best_pair["row_delta"] if best_pair is not None else None
        ),
        "label_value_same_row": (
            bool(best_pair["same_row"]) if best_pair is not None else None
        ),
        "label_value_labels_between": (
            int(best_pair["labels_between"]) if best_pair is not None else None
        ),
        "page_pair_read_in_observations": bool(
            label_token_in_observations and value_in_observations
        ),
        "printed_value_complete_in_observations": bool(value_complete),
        "value_fragment_observations": len(fragments),
        "value_split_exact_reconstruction": bool(split_exact),
    }


def classify_reason(
    facts: Mapping[str, Any],
    *,
    qualification: Mapping[str, Any] | None,
    failed_checks: Sequence[str],
) -> dict[str, str]:
    """Map the measured facts to one closed-list class plus a structural detail code."""

    checks = dict((qualification or {}).get("checks") or {})
    has_checks = bool(checks)
    labelled = bool(checks.get("labelled_field", False)) if has_checks else False
    single = bool(checks.get("single_admitted_candidate", False)) if has_checks else False
    context = bool(checks.get("field_context", False)) if has_checks else False
    confidence = bool(checks.get("ocr_confidence_ok", True)) if has_checks else True
    split_value = bool(
        not facts.get("printed_value_in_identity_runs")
        and not facts.get("printed_value_complete_in_observations")
        and int(facts.get("value_fragment_observations") or 0) >= 2
    )

    if not has_checks:
        if facts.get("merged_label_run") and not facts.get("drawing_label_runs"):
            return {
                "reason_class": "label_not_detected",
                "detail": "label_text_merged_into_adjacent_run",
            }
        if split_value:
            return {
                "reason_class": "value_split_across_observations",
                "detail": "value_fragments_not_assembled",
            }
        if not facts.get("drawing_label_runs") and not facts.get(
            "printed_value_in_identity_runs"
        ):
            return {
                "reason_class": "other",
                "detail": (
                    "identity_evidence_lacks_printed_pair"
                    if facts.get("complete_reading_in_other_role")
                    else "identity_evidence_lacks_printed_pair_no_other_role"
                ),
            }
        return {"reason_class": "other", "detail": "no_ocr_only_candidate"}

    if not labelled:
        if facts.get("merged_label_run") and not facts.get("drawing_label_runs"):
            return {
                "reason_class": "label_not_detected",
                "detail": "label_text_merged_into_adjacent_run",
            }
        if split_value:
            return {
                "reason_class": "value_split_across_observations",
                "detail": "value_fragments_not_assembled",
            }
        if not facts.get("drawing_label_runs"):
            if not facts.get("printed_value_in_identity_runs"):
                return {
                    "reason_class": "other",
                    "detail": (
                        "identity_evidence_lacks_printed_pair"
                        if facts.get("complete_reading_in_other_role")
                        else "identity_evidence_lacks_printed_pair_no_other_role"
                    ),
                }
            return {
                "reason_class": "label_not_detected",
                "detail": "label_not_a_standalone_run",
            }
        if not facts.get("printed_value_in_identity_runs"):
            return {
                "reason_class": "other",
                "detail": "printed_value_missing_from_identity_runs",
            }
        return {
            "reason_class": "label_detected_not_adjacent",
            "detail": "value_slot_geometry_rejected",
        }
    if not single:
        return {
            "reason_class": "multiple_admitted_candidates",
            "detail": "more_than_one_admitted_label_value",
        }
    if not context:
        return {"reason_class": "field_context_missing", "detail": "no_field_context"}
    if not confidence:
        return {"reason_class": "confidence_below_bar", "detail": "below_0_80"}
    return {
        "reason_class": "other",
        "detail": "failed:" + ",".join(sorted(failed_checks)),
    }


def _build_fixture(case: Mapping[str, Any], workdir: Path) -> tuple[Path, dict[str, Any]]:
    from tests._stage3_real_fixtures import (  # noqa: PLC0415
        build_deskew_activation_titleblock_pdf,
        build_mixed_rotated_titleblock_pdf,
        build_raster_text_pdf,
        build_rotated_titleblock_pdf,
        build_skewed_titleblock_pdf,
    )

    builder = case["builder"]
    args = dict(case["builder_args"])
    page = workdir / f"{case['case_id']}.pdf"
    if builder == "raster_text":
        return build_raster_text_pdf(page, **args)
    if builder == "rotated":
        truth = build_rotated_titleblock_pdf(page, **args)
        return truth["path"], truth
    if builder == "skewed":
        truth = build_skewed_titleblock_pdf(page, **args)
        return truth["path"], truth
    if builder == "mixed_rotated":
        truth = build_mixed_rotated_titleblock_pdf(page, **args)
        return truth["path"], truth
    if builder == "deskew":
        truth = build_deskew_activation_titleblock_pdf(page, **args)
        return truth["path"], truth
    raise ValueError(f"unknown fixture builder: {builder}")


def _verkis_spans() -> list[Any]:
    """The strict-xfail Verkis fixture's synthetic OCR spans, unchanged.

    Mirrors ``tests/test_real_drawing_verkis_regression.py`` (same text, coordinates,
    directions and confidence); the probe only observes what the test already builds.
    """

    from bim_engine.textgroups import SpanRef  # noqa: PLC0415

    spans: list[tuple[str, float, float, float, float, int]] = [
        ("ADALGATA 64, REYKJANESBAE", 2052, 1507, 2278, 1522, 1),
        ("VERSLUNAR- OG SKRIFSTOFUBYGGING", 2052, 1528, 2289, 1541, 2),
        ("BURDARVIRKI", 2052, 1546, 2136, 1559, 3),
        ("Almennar skýringar", 2051, 1562, 2159, 1579, 4),
        ("VERKFANG 17184", 2050, 1606, 2149, 1621, 5),
        ("TEIKNING", 2141, 1608, 2190, 1620, 6),
        ("C50.030", 2245, 1606, 2303, 1621, 7),
        ("A", 2308, 1607, 2322, 1620, 8),
    ]
    return [
        SpanRef(
            block_no=block,
            line_no=0,
            span_no=0,
            text=text,
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            direction_x=1.0,
            direction_y=0.0,
            evidence_origin="ocr",
            confidence=0.9,
        )
        for text, x0, y0, x1, y1, block in spans
    ]


def _run_verkis_case(case: Mapping[str, Any]) -> dict[str, Any]:
    from bim_engine.drawing_identity import build_identity  # noqa: PLC0415
    from bim_engine.textgroups import group_text_runs  # noqa: PLC0415

    profile = get_profile("verkis_is")
    runs = group_text_runs(_verkis_spans(), profile)
    identity = build_identity(
        "p" * 64,
        "scan.pdf",
        runs,
        profile,
        float(case["page_w"]),
        float(case["page_h"]),
    )
    return _analyse(
        case,
        identity=identity,
        runs=runs,
        observations=(),
        persisted=None,
        region_rows=(),
        deskew_attempts=None,
        profile_name=profile.name,
        titleblock=identity.titleblock,
    )


def _run_ocr_case(case: Mapping[str, Any], workdir: Path) -> dict[str, Any]:
    from bim_engine.config import Config  # noqa: PLC0415
    from bim_engine.indexing import IndexingController  # noqa: PLC0415
    from bim_engine.storage import Database  # noqa: PLC0415
    from tests._ocr_network import block_python_network  # noqa: PLC0415
    from tests._stage3_fixtures import seed_pdf_run  # noqa: PLC0415

    pdf, _truth = _build_fixture(case, workdir)
    data_dir = workdir / "data"
    cfg = Config(
        data_dir=data_dir,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=int(case["dpi"]),
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, puid = seed_pdf_run(db, pdf)
    controller = IndexingController(db, cfg)
    with block_python_network():
        controller.index_run(run_id)
    outcome = controller._last_ocr_outcome
    row = db.conn.execute(
        "SELECT full_identifier, titleblock_identifier, evidence_json "
        "FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    evidence = json.loads(row["evidence_json"]) if row and row["evidence_json"] else {}
    persisted_full = str(row["full_identifier"]) if row and row["full_identifier"] else None
    runs = tuple(getattr(outcome, "identity_runs", ()) or ())
    observations = tuple(getattr(outcome, "observations", ()) or ())
    page = None
    try:
        page = db.conn.execute(
            "SELECT width_pt, height_pt FROM pages WHERE page_uid = ?", (puid,)
        ).fetchone()
    except Exception:  # pragma: no cover - older schema; case dimensions are enough
        page = None
    page_w = float(page["width_pt"]) if page else float(case["page_w"])
    page_h = float(page["height_pt"]) if page else float(case["page_h"])
    profile_name = str(evidence.get("profile") or "default")
    titleblock = extract_titleblock(runs, get_profile(profile_name), page_w, page_h)
    region_rows = db.conn.execute(
        "SELECT region_key, role, bbox_json, status FROM ocr_regions "
        "WHERE page_uid = ?",
        (puid,),
    ).fetchall()
    deskew_attempts = getattr(outcome, "deskew_attempts", None)
    return _analyse(
        case,
        identity=None,
        runs=runs,
        observations=observations,
        persisted=evidence,
        region_rows=region_rows,
        deskew_attempts=deskew_attempts,
        profile_name=profile_name,
        titleblock=titleblock,
        persisted_full_identifier=persisted_full,
    )


def _titleblock_fields(titleblock: Any) -> list[Any]:
    if titleblock is None:
        return []
    return list(getattr(titleblock, "field_observations", ()) or ())


def _analyse(
    case: Mapping[str, Any],
    *,
    identity: Any = None,
    runs: Sequence[Any],
    observations: Sequence[Any],
    persisted: Mapping[str, Any] | None,
    region_rows: Sequence[Any],
    deskew_attempts: int | None,
    profile_name: str,
    titleblock: Any = None,
    persisted_full_identifier: str | None = None,
) -> dict[str, Any]:
    evidence = dict(persisted or {})
    if identity is not None:
        evidence = dict(identity.evidence or {})
    qualification = dict(evidence.get("ocr_identity_qualification") or {})
    checks = dict(qualification.get("checks") or {})
    authority = (
        str(identity.identifier_authority)
        if identity is not None
        else str(evidence.get("identifier_authority") or "")
    )
    reason_text = str(
        identity.identifier_authority_reason
        if identity is not None
        else (evidence.get("identifier_authority_reason") or "")
    )
    failed_checks = [
        name
        for name, ok in (
            ("labelled_field", bool(checks.get("labelled_field", False))),
            (
                "single_admitted_candidate",
                bool(checks.get("single_admitted_candidate", False)),
            ),
            ("no_reported_ambiguity", bool(checks.get("no_reported_ambiguity", False))),
            ("ocr_confidence_ok", bool(checks.get("ocr_confidence_ok", True))),
            ("field_context", bool(checks.get("field_context", False))),
            ("standalone_value", bool(checks.get("standalone_value", False))),
        )
        if name in checks and not ok
    ]
    facts = binding_facts(
        runs,
        observations,
        profile_name=profile_name,
        printed_identifier=str(case["printed_identifier"]),
    )
    slot_fields = [
        field
        for field in _titleblock_fields(titleblock)
        if str(getattr(field, "key", "")) == "drawing_number"
        and str(getattr(field, "method", "")).startswith("titleblock_label_slot")
    ]
    hypotheses = list(evidence.get("identifier_hypotheses") or ())
    admitted = [h for h in hypotheses if h.get("admitted")]
    selected_value = _compact(
        str(
            identity.titleblock_identifier
            if identity is not None
            else (evidence.get("titleblock_identifier") or "")
        )
    )
    winning_sources = sorted(
        {
            str(h.get("source") or "")
            for h in admitted
            if _compact(str(h.get("normalized") or "")) == selected_value
        }
        if selected_value
        else set()
    )
    region_roles: dict[str, int] = {}
    prior_x_fraction = None
    page_w = float(case["page_w"])
    for row in region_rows:
        role = str(row["role"])
        region_roles[role] = region_roles.get(role, 0) + 1
        if str(row["region_key"]).startswith("titleblock-prior"):
            try:
                bbox = json.loads(row["bbox_json"] or "[]")
            except (TypeError, ValueError):
                continue
            if len(bbox) == 4 and page_w > 0:
                fraction = round(float(bbox[0]) / page_w, 4)
                prior_x_fraction = (
                    fraction if prior_x_fraction is None else min(prior_x_fraction, fraction)
                )
    classification = classify_reason(
        facts,
        qualification=qualification if checks else None,
        failed_checks=failed_checks,
    )
    complete = bool(facts["complete_reading_in_other_role"])
    page_pair = bool(facts["page_pair_read_in_observations"])
    value_complete = bool(facts["printed_value_complete_in_observations"])
    identity_pair = bool(
        facts["label_token_in_identity_runs"]
        and facts["printed_value_in_identity_runs"]
    )
    row_delta = facts["label_value_row_delta_label_heights"]
    clean_pair = bool(
        facts["label_value_pair_present"]
        and facts["label_value_labels_between"] == 0
        and (
            facts["label_value_same_row"]
            or (row_delta is not None and abs(float(row_delta)) <= 2.0)
        )
    )
    if facts["merged_label_run"] and not slot_fields:
        verdict = "B"
    elif page_pair and not identity_pair:
        verdict = "B" if value_complete else "C"
    elif page_pair and identity_pair and not slot_fields:
        verdict = "B" if clean_pair else "C"
    elif (
        not page_pair
        and not facts["printed_value_in_observations"]
        and not facts["value_fragment_observations"]
        and checks
    ):
        verdict = "A"
    else:
        verdict = "C"
    record: dict[str, Any] = {
        "case_id": case["case_id"],
        "test_ids": list(case["test_ids"]),
        "fixture": case["fixture"],
        "page_class": (
            "synthetic_spans"
            if not case["dpi"]
            else (
                "mixed_native_scanned"
                if case["fixture"] == "mixed_native_plus_rotated_scan"
                else "raster_only"
            )
        ),
        "identity_present": bool(
            identity.full_identifier
            if identity is not None
            else persisted_full_identifier
        ),
        "identifier_authority": authority,
        "authority_reason_mentions": sorted(
            name for name in (
                "labelled_field",
                "single_admitted_candidate",
                "field_context",
                "standalone_value",
                "ocr_confidence",
                "no_reported_ambiguity",
            )
            if name in reason_text
        ),
        "qualification_status": str(qualification.get("status") or ""),
        "qualification_checks": {
            key: checks[key]
            for key in sorted(checks)
            if key
            in (
                "labelled_field",
                "single_admitted_candidate",
                "no_reported_ambiguity",
                "ocr_confidence_ok",
                "field_context",
                "standalone_value",
                "label_text_reliable",
                "native_text_reliable",
            )
        },
        "failed_checks": failed_checks,
        "titleblock_candidate_present": bool(selected_value),
        "winning_sources": winning_sources,
        "hypotheses_total": len(hypotheses),
        "hypotheses_admitted": len(admitted),
        "hypotheses_rejected": len(hypotheses) - len(admitted),
        "drawing_number_label_slot_observations": len(slot_fields),
        "regions_by_role": dict(sorted(region_roles.items())),
        "titleblock_prior_x_fraction": prior_x_fraction,
        "deskew_attempts": deskew_attempts,
        **facts,
        "reason_class": classification["reason_class"],
        "structural_detail": classification["detail"],
        "classification": verdict,
        "probe_version": PROBE_VERSION,
        "authority_contract_version": str(
            evidence.get("identity_authority_contract_version") or ""
        ),
    }
    if "shared_run_note" in case:
        record["shared_run_note"] = case["shared_run_note"]
    return record


def collect(cases: Sequence[Mapping[str, Any]], workdir: Path) -> list[dict[str, Any]]:
    """Run each distinct fixture once and attach duplicate test ids to that record."""

    workdir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    by_run: dict[str, dict[str, Any]] = {}
    for case in cases:
        run_key = str(case["run_key"])
        if run_key in by_run:
            shared = dict(by_run[run_key])
            shared["case_id"] = case["case_id"]
            shared["test_ids"] = list(case["test_ids"])
            if "shared_run_note" in case:
                shared["shared_run_note"] = case["shared_run_note"]
            records.append(shared)
            continue
        case_dir = workdir / str(case["case_id"])
        if case_dir.exists():
            # A re-run must not collide with its own previous disposable database.
            shutil.rmtree(case_dir)
        case_dir.mkdir(parents=True, exist_ok=True)
        if case["builder"] == "verkis":
            record = _run_verkis_case(case)
        else:
            record = _run_ocr_case(case, case_dir)
        by_run[run_key] = record
        records.append(record)
    return records


def summarise(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def counter(key: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in records:
            value = str(record.get(key) or "")
            counts[value] = counts.get(value, 0) + 1
        return dict(sorted(counts.items()))

    return {
        "probe_version": PROBE_VERSION,
        "cases_total": len(records),
        "identity_present": sum(1 for r in records if r["identity_present"]),
        "identity_refused": sum(1 for r in records if not r["identity_present"]),
        "authority_counts": counter("identifier_authority"),
        "reason_class_counts": counter("reason_class"),
        "classification_counts": counter("classification"),
        "qualification_status_counts": counter("qualification_status"),
        "cases_with_printed_value_in_identity_runs": sum(
            1 for r in records if r["printed_value_in_identity_runs"]
        ),
        "cases_with_complete_reading_in_other_role": sum(
            1 for r in records if r["complete_reading_in_other_role"]
        ),
        "cases_with_merged_label_run": sum(
            1 for r in records if r["merged_label_run"]
        ),
        "cases_with_titleblock_prior_region": sum(
            1 for r in records if r["titleblock_prior_x_fraction"] is not None
        ),
        "cases_with_failed_checks": sum(
            1 for r in records if r["failed_checks"]
        ),
    }


def write_outputs(
    records: Sequence[Mapping[str, Any]], output_dir: Path
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {
        "phase": "EV-13A",
        "probe": "ocr_identity_probe",
        "summary": summarise(records),
        "cases": [_public_record(record) for record in records],
    }
    json_path = output_dir / "results_13a.json"
    json_path.write_text(
        json.dumps(results, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tsv_path = output_dir / "cases_13a.tsv"
    flat_rows = []
    for record in records:
        public = _public_record(record)
        flat_rows.append(
            {
                key: value
                for key, value in public.items()
                if not isinstance(value, (dict, list))
            }
        )
    fieldnames: list[str] = []
    for row in flat_rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with tsv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(flat_rows)
    return json_path, tsv_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--cases",
        nargs="*",
        default=None,
        help="optional case ids to run (default: all)",
    )
    args = parser.parse_args(argv)
    selected = [
        case for case in CASES if not args.cases or case["case_id"] in args.cases
    ]
    if not selected:
        parser.error("no known case ids selected")
    output_dir = Path(args.output_dir)
    records = collect(selected, output_dir)
    json_path, tsv_path = write_outputs(records, output_dir)
    summary = summarise(records)
    print(
        "EV-13A probe: "
        f"{summary['cases_total']} cases, "
        f"{summary['identity_refused']} refused, "
        f"authority={summary['authority_counts']}, "
        f"reason={summary['reason_class_counts']}, "
        f"classification={summary['classification_counts']}"
    )
    print(f"wrote {json_path.name} and {tsv_path.name}")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry
    raise SystemExit(main())
