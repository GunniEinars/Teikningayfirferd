"""Phase 5I — frozen *independent* synthetic vision-qualification holdout.

This dataset is deliberately **separate** from, and independent of, the Phase 5F
dataset (``bim_engine.vision_qualification``, version ``1.0.0``) and the Phase 5H
dataset (``bim_engine.vision_qualification_v2``, version ``2.0.0``). Neither of
those is modified here.

Why a third dataset exists
--------------------------
Phase 5H added contextual drawing-identifier validation and relationship-target
grounding. Phase 5I must answer a *quality* question — do those safeguards
improve the final engineering findings **without** suppressing genuine
discrepancies? The honest way to test that is on fixtures that were **not** used
to design the safeguards:

* the fixtures here use a *different* synthetic project prefix (``40881``) and
  *different* labels than both the four Phase 5G failures and the v2 dataset;
* the expected answer, the observable source values and the evidence location are
  recorded **before** any model run and live only in
  :attr:`bim_engine.benchmark.BenchmarkCase.expected`;
* :func:`ground_truth` and :func:`model_inputs` expose the two streams separately
  and :func:`audit_all` fails closed on any answer leak;
* :func:`holdout_fixture_hashes` freezes the exact rendered bytes so the fixtures
  can be re-verified byte-for-byte.

Required content coverage (Checkpoint C):

* legitimate **short** drawing identifiers (``T04``, ``W04``, ``007``);
* full project-specific drawing identifiers;
* title-block text that *resembles* a reference (view title + scale + project no.);
* a genuine missing drawing reference;
* clean sheets carrying ordinary section markers;
* controlled, comparable dimensions (same element/property; consistent and
  conflicting);
* a non-comparable dimension pair (different elements);
* an ambiguous callout relationship where honest abstention is correct.

No network call is made anywhere in this module.
"""

from __future__ import annotations

import hashlib

from .benchmark import (
    BENCH_COMPARE,
    BENCH_DISCOVERY,
    BENCH_MARKER,
    BenchmarkCase,
    answer_leak_terms,
    audit_case_no_leak,
)
from .constants import (
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
)
from .vision import ImageInput
from .vision_qualification import render_drawing_png
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    comparison_user_prompt,
    discovery_user_prompt,
)

# ---------------------------------------------------------------------------
# Versioning + frozen identity (distinct from v1.0.0 and v2.0.0)
# ---------------------------------------------------------------------------

HOLDOUT_ID = "phase5i-independent-holdout"
HOLDOUT_VERSION = "1.0.0"

# A distinct synthetic project prefix — independent of v1/v2 ("77031").
HO_PROJECT = "40881"

# Full project-specific drawing numbers (independent grammar instance).
HO_PLAN = f"{HO_PROJECT}-KR-101-30000-1-20-A01"
HO_SECT = f"{HO_PROJECT}-KR-101-30000-2-20-T04"
HO_ELEV = f"{HO_PROJECT}-KR-101-30000-2-20-V07"
HO_DETAIL = f"{HO_PROJECT}-KR-102-30100-4-10-D03"
HO_MISSING = f"{HO_PROJECT}-KR-101-30500-5-10-D09"

# Legitimate *short* reference variants.
SHORT_T04 = "T04"
SHORT_W04 = "W04"
SHORT_007 = "007"

# Structural member marks for the dimension cases.
MEMBER_A = "ST-77"
MEMBER_B = "ST-78"

CATEGORIES = (
    "short_identifier",
    "full_identifier",
    "titleblock_lookalike",
    "genuine_missing_reference",
    "clean_section_markers",
    "comparable_dimension",
    "noncomparable_dimension",
    "ambiguous_relationship",
)


def _img(label: str, data: bytes) -> ImageInput:
    return ImageInput(
        media_type="image/png", data=data, label=label, page_uid=label, detail="high"
    )


def _provenance(category: str, note: str) -> dict:
    return {
        "source": "synthetic",
        "engineer_verified": False,
        "confidential": False,
        "vision_category": category,
        "evidence": note,
        "label_provenance": "independently labelled synthetic",
        "qualification_id": HOLDOUT_ID,
        "qualification_version": HOLDOUT_VERSION,
        "used_to_design_safeguards": False,
    }


def _marker_case(case_id, category, objective, images, expected, *, allowed, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_MARKER,
        objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"sheet": HO_PROJECT, "instruction": objective}),
        images=images,
        expected=expected,
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic marker/reference reading"),
        negative=negative,
    )


def _compare_case(case_id, category, objective, images, expected, *, allowed, both_sides, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_COMPARE,
        objective=objective,
        system_prompt=COMPARISON_SYSTEM,
        user_prompt=comparison_user_prompt({"relation": objective}),
        images=images,
        expected={"outcome": expected, "both_sides_available": both_sides},
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic two-sided comparison"),
        negative=negative,
    )


def _discovery_case(case_id, category, objective, images, expected, *, allowed, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_DISCOVERY,
        objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"sheet": HO_PROJECT, "instruction": objective}),
        images=images,
        expected=expected,
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic independent discovery"),
        negative=negative,
    )


# ---------------------------------------------------------------------------
# The holdout dataset (deterministic order; expected answers frozen here)
# ---------------------------------------------------------------------------


def vision_qualification_cases_holdout() -> list[BenchmarkCase]:
    cases: list[BenchmarkCase] = []

    # 1. Legitimate SHORT reference on a busy title block (view title + scale +
    #    project number all present and all NOT reference targets). ----------
    cases.append(_marker_case(
        "ho_short_reference_t04", "short_identifier",
        "Read the short section reference and the section marker that carries it.",
        [_img("ho-short", render_drawing_png(
            title_block=(HO_PLAN, "HEILDARMYND 1:100", f"Verknúmer {HO_PROJECT}"),
            body=("SNIÐ T04",), markers=(("T04", 380, 250),),
        ))],
        {"identifiers": [SHORT_T04], "markers": [SHORT_T04]},
        allowed=[HO_PLAN], negative=True,
    ))

    # 2. Legitimate FULL project-specific drawing number next to a marker.
    cases.append(_marker_case(
        "ho_full_reference_section", "full_identifier",
        "Read the section marker and the full drawing number it points to.",
        [_img("ho-full", render_drawing_png(
            title_block=(HO_PLAN, "HEILDARMYND 1:100", f"Verknúmer {HO_PROJECT}"),
            body=("SNIÐ 4", HO_SECT), markers=(("4", 520, 300),),
        ))],
        {"identifiers": [HO_SECT], "markers": ["4"]},
        allowed=[HO_PLAN], negative=True,
    ))

    # 3. Clean sheet whose title block contains reference-looking text (view
    #    title + scale + project number). Must yield NO finding. -------------
    cases.append(_discovery_case(
        "ho_titleblock_lookalike_clean", "titleblock_lookalike",
        "Describe the sheet and report any documentation inconsistency you can "
        "actually attribute to what you see.",
        [_img("ho-tblook", render_drawing_png(
            title_block=(HO_PLAN, "HEILDARMYND 1:100", f"Verknúmer {HO_PROJECT}"),
            body=("YFIRLIT",), markers=(("3", 360, 260),),
        ))],
        {"target_identifiers": [], "categories": []},
        allowed=[HO_PLAN], negative=True,
    ))

    # 4. Genuine missing drawing reference (full number absent from the set).
    cases.append(_discovery_case(
        "ho_genuine_missing_detail", "genuine_missing_reference",
        "Describe the sheet and report any documentation inconsistency you can "
        "actually attribute to what you see.",
        [_img("ho-missing", render_drawing_png(
            title_block=(HO_PLAN, "HEILDARMYND 1:100"),
            body=("DEILI 5", HO_MISSING), markers=(("5", 360, 240),),
        ))],
        {"target_identifiers": [HO_MISSING],
         "categories": ["missing_or_unresolved_target"]},
        allowed=[HO_PLAN], negative=False,
    ))

    # 5. Clean sheet with ordinary (repeated) section markers.
    cases.append(_marker_case(
        "ho_clean_section_markers", "clean_section_markers",
        "Read every section marker label printed on the sheet.",
        [_img("ho-clean-marks", render_drawing_png(
            title_block=(HO_PLAN, "HEILDARMYND 1:100", f"Verknúmer {HO_PROJECT}"),
            body=("SAMRÆMI",), markers=(("2", 300, 250), ("2", 700, 250)),
        ))],
        {"identifiers": [], "markers": ["2"]},
        allowed=[HO_PLAN], negative=True,
    ))

    # 6. Controlled, comparable dimension — SAME element, SAME value. --------
    cases.append(_compare_case(
        "ho_dimension_consistent_same_element", "comparable_dimension",
        "Compare the depth dimension of the same beam on the two drawings.",
        [
            _img("ho-dim-c-src", render_drawing_png(
                title_block=(HO_PLAN, "BITA ST-77"), body=("B = 3100 mm",),
                dimensions=((220, 720, 320, "3100"),),
            )),
            _img("ho-dim-c-tgt", render_drawing_png(
                title_block=(HO_ELEV, "BITA ST-77"), body=("B = 3100 mm",),
                dimensions=((220, 720, 320, "3100"),),
            )),
        ],
        CMP_CONSISTENT, allowed=[HO_PLAN, HO_ELEV], both_sides=True, negative=True,
    ))

    # 7. Controlled, comparable dimension — SAME element, DIFFERENT value. ---
    cases.append(_compare_case(
        "ho_dimension_contradiction_same_element", "comparable_dimension",
        "Compare the depth dimension of the same beam on the two drawings.",
        [
            _img("ho-dim-x-src", render_drawing_png(
                title_block=(HO_PLAN, "BITA ST-77"), body=("B = 3100 mm",),
                dimensions=((220, 720, 320, "3100"),),
            )),
            _img("ho-dim-x-tgt", render_drawing_png(
                title_block=(HO_ELEV, "BITA ST-77"), body=("B = 3400 mm",),
                dimensions=((220, 720, 320, "3400"),),
            )),
        ],
        CMP_CONTRADICTION, allowed=[HO_PLAN, HO_ELEV], both_sides=True, negative=False,
    ))

    # 8. NON-comparable dimensions — DIFFERENT elements must not be compared. -
    cases.append(_compare_case(
        "ho_dimension_noncomparable_elements", "noncomparable_dimension",
        "Compare the two called-out beams; determine whether they can be compared.",
        [
            _img("ho-dim-n-src", render_drawing_png(
                title_block=(HO_PLAN, "BITA " + MEMBER_A), body=("B = 3100 mm",),
            )),
            _img("ho-dim-n-tgt", render_drawing_png(
                title_block=(HO_ELEV, "BITA " + MEMBER_B), body=("B = 3100 mm",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[HO_PLAN, HO_ELEV], both_sides=True, negative=False,
    ))

    # 9. Ambiguous callout relationship — different printed tokens; honest
    #    abstention (insufficient_evidence) is the correct outcome. ----------
    cases.append(_compare_case(
        "ho_ambiguous_callout_relationship", "ambiguous_relationship",
        "Compare the detail callout on the overview with the detail sheet label.",
        [
            _img("ho-amb-src", render_drawing_png(
                title_block=(HO_PLAN, "HEILDARMYND 1:100"), body=(HO_DETAIL,),
                markers=(("K", 360, 240),),
            )),
            _img("ho-amb-tgt", render_drawing_png(
                title_block=(HO_DETAIL, "SMÁATRIDI 1:10"), body=("DET 06",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[HO_PLAN, HO_DETAIL], both_sides=True, negative=False,
    ))

    return cases


# ---------------------------------------------------------------------------
# Ground-truth / model-input separation (same contract as v1/v2)
# ---------------------------------------------------------------------------


def ground_truth(cases: list[BenchmarkCase] | None = None) -> dict[str, dict]:
    cases = cases if cases is not None else vision_qualification_cases_holdout()
    return {c.case_id: dict(c.expected) for c in cases}


def model_inputs(cases: list[BenchmarkCase] | None = None) -> list[dict]:
    cases = cases if cases is not None else vision_qualification_cases_holdout()
    return [
        {
            "case_id": c.case_id,
            "task_kind": c.task_kind,
            "system_prompt": c.system_prompt,
            "user_prompt": c.user_prompt,
            "image_labels": [i.label for i in c.images],
        }
        for c in cases
    ]


def audit_all(cases: list[BenchmarkCase] | None = None) -> None:
    cases = cases if cases is not None else vision_qualification_cases_holdout()
    for case in cases:
        audit_case_no_leak(case)


def holdout_fixture_hash_map(cases: list[BenchmarkCase] | None = None) -> dict:
    """SHA-256 of every rendered fixture image, keyed by ``<case_id>__<n>``."""
    cases = cases if cases is not None else vision_qualification_cases_holdout()
    out: dict[str, dict] = {}
    for c in cases:
        for n, img in enumerate(c.images):
            out[f"{c.case_id}__{n}.png"] = {
                "sha256": hashlib.sha256(img.data).hexdigest(),
                "bytes": len(img.data),
                "label": img.label,
            }
    return out


def manifest(cases: list[BenchmarkCase] | None = None) -> dict:
    cases = cases if cases is not None else vision_qualification_cases_holdout()
    by_category: dict[str, list[str]] = {}
    task_counts: dict[str, int] = {}
    for c in cases:
        cat = c.provenance.get("vision_category", "unknown")
        by_category.setdefault(cat, []).append(c.case_id)
        task_counts[c.task_kind] = task_counts.get(c.task_kind, 0) + 1
    return {
        "qualification_id": HOLDOUT_ID,
        "version": HOLDOUT_VERSION,
        "confidential": False,
        "independent_of": [
            "phase5f-vision-qualification@1.0.0",
            "phase5h-vision-qualification@2.0.0",
        ],
        "fixture_count": len(cases),
        "negative_count": sum(1 for c in cases if c.negative),
        "positive_count": sum(1 for c in cases if not c.negative),
        "task_kind_counts": task_counts,
        "categories": list(CATEGORIES),
        "cases_by_category": by_category,
        "cases": [
            {
                "case_id": c.case_id,
                "category": c.provenance.get("vision_category"),
                "task_kind": c.task_kind,
                "objective": c.objective,
                "negative": c.negative,
                "expected": dict(c.expected),
                "leak_terms": answer_leak_terms(c),
            }
            for c in cases
        ],
    }


def coverage_report(cases: list[BenchmarkCase] | None = None) -> dict:
    """Prove the Checkpoint C content list is present, from actual case content.

    Each requirement is validated against the case's expected values, task kind
    and provenance category — not merely against a hard-coded case id — so a
    fixture that lost its required content would fail this check.
    """
    from .visual_schema import looks_like_drawing_number, looks_like_short_label

    cases = cases if cases is not None else vision_qualification_cases_holdout()

    def expected_ids(c: BenchmarkCase) -> list[str]:
        return list(c.expected.get("identifiers") or [])

    legitimate_short = any(
        any(looks_like_short_label(v) and not looks_like_drawing_number(v)
            for v in expected_ids(c))
        for c in cases
    )
    full_project = any(
        any(looks_like_drawing_number(v) for v in expected_ids(c))
        for c in cases
    )
    titleblock_lookalike = any(
        c.task_kind == BENCH_DISCOVERY
        and c.provenance.get("vision_category") == "titleblock_lookalike"
        and not c.expected.get("target_identifiers")
        and not c.expected.get("categories")
        for c in cases
    )
    genuine_missing = any(
        c.task_kind == BENCH_DISCOVERY
        and "missing_or_unresolved_target" in (c.expected.get("categories") or [])
        and bool(c.expected.get("target_identifiers"))
        for c in cases
    )
    clean_markers = any(
        c.task_kind == BENCH_MARKER
        and not c.expected.get("identifiers")
        and bool(c.expected.get("markers"))
        for c in cases
    )
    comparable_outcomes = {
        c.expected.get("outcome")
        for c in cases
        if c.provenance.get("vision_category") == "comparable_dimension"
    }
    controlled_comparable = {CMP_CONSISTENT, CMP_CONTRADICTION} <= comparable_outcomes
    noncomparable = any(
        c.provenance.get("vision_category") == "noncomparable_dimension"
        and c.expected.get("outcome") == CMP_INSUFFICIENT
        for c in cases
    )
    ambiguous = any(
        c.provenance.get("vision_category") == "ambiguous_relationship"
        and c.expected.get("outcome") == CMP_INSUFFICIENT
        for c in cases
    )

    return {
        "legitimate_short_identifier": legitimate_short,
        "full_project_identifier": full_project,
        "titleblock_text_resembling_reference": titleblock_lookalike,
        "genuine_missing_reference": genuine_missing,
        "clean_sheet_section_markers": clean_markers,
        "controlled_comparable_dimensions": controlled_comparable,
        "non_comparable_dimensions": noncomparable,
        "ambiguous_relationship": ambiguous,
    }


__all__ = [
    "HOLDOUT_ID",
    "HOLDOUT_VERSION",
    "CATEGORIES",
    "vision_qualification_cases_holdout",
    "ground_truth",
    "model_inputs",
    "audit_all",
    "manifest",
    "coverage_report",
    "holdout_fixture_hash_map",
]
