"""Phase 5H — frozen vision-qualification dataset **v2** (offline fixtures).

This is a *new, separately versioned* qualification dataset. It deliberately
leaves the Phase 5F/5G dataset (``bim_engine.vision_qualification``, version
``1.0.0``) byte-for-byte unchanged so the frozen 11/16 live trial result can
never be silently rewritten. It reuses exactly the same infrastructure:

* :mod:`bim_engine.benchmark` — the request → validation → scoring harness and
  its fail-closed leak guard;
* :mod:`bim_engine.visual_schema` — the production prompts and validators;
* :func:`bim_engine.vision_qualification.render_drawing_png` — the rendering
  conventions used to build every frozen sheet.

What v2 adds (the Phase 5H Checkpoint H coverage list):

* numeric dimension extraction and equivalent-unit value extraction;
* comparable element identity (same element vs. genuinely different elements);
* short *legitimate* drawing-number variations (``E01``, ``S02``, ``001``) next
  to full project drawing numbers;
* clean drawings carrying confusing labels (view title + scale + project number)
  must still yield no discrepancy;
* a genuine missing-reference case (proves real defects are still detected);
* the ambiguous ``D`` / ``DET 01`` marker relationship from Phase 5G ``vq04`` is
  made explicit: an *ambiguous* variant (honest abstention is correct) and a
  *clarified* variant where the printed labels objectively match.

Design rules (enforced by ``tests/test_phase5h_vision_qualification_v2.py``):

* every fixture is synthetic and non-confidential;
* the expected outcome is defined before any model run and lives only in
  :attr:`bim_engine.benchmark.BenchmarkCase.expected` (never prompted);
* :func:`ground_truth` and :func:`model_inputs` expose the two streams
  separately, and :func:`audit_all` fails closed on any leak;
* no network call is made — the dataset is only ever executed through a caller
  supplied provider (offline scripted responders in tests).
"""

from __future__ import annotations

from .benchmark import (
    BENCH_COMPARE,
    BENCH_DISCOVERY,
    BENCH_MARKER,
    BENCH_VERIFY,
    BenchmarkCase,
    answer_leak_terms,
    audit_case_no_leak,
)
from .constants import (
    ASSESS_INSUFFICIENT,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
)
from .vision import ImageInput
from .vision_qualification import render_drawing_png
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    VERIFICATION_SYSTEM,
    comparison_user_prompt,
    discovery_user_prompt,
    verification_user_prompt,
)

# ---------------------------------------------------------------------------
# Versioning + frozen identity (distinct from v1.0.0)
# ---------------------------------------------------------------------------

VISION_QUALIFICATION_ID_V2 = "phase5h-vision-qualification"
VISION_QUALIFICATION_VERSION_V2 = "2.0.0"

VQ2_PROJECT = "77031"

# Full project drawing numbers (canonical grammar).
PLAN = f"{VQ2_PROJECT}-TC-902-20000-1-10-P01"
SECT_A = f"{VQ2_PROJECT}-TC-902-20000-2-10-S01"
ELEV = f"{VQ2_PROJECT}-TC-902-20000-2-10-E01"
DETAIL = f"{VQ2_PROJECT}-TC-902-20100-3-10-001"
MISSING = f"{VQ2_PROJECT}-TC-902-20200-3-10-001"
BEAM_B12 = f"{VQ2_PROJECT}-B12"
BEAM_B13 = f"{VQ2_PROJECT}-B13"

# Legitimate *short* reference variants (the Phase 5H Checkpoint C requirement:
# identifiers may be short or long, project-specific). ``E01``/``S02`` are
# section/elevation marks and ``001`` is a numeric detail mark.
SHORT_E01 = "E01"
SHORT_S02 = "S02"
SHORT_001 = "001"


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
        "qualification_id": VISION_QUALIFICATION_ID_V2,
        "qualification_version": VISION_QUALIFICATION_VERSION_V2,
    }


def _marker_case(case_id, category, objective, images, expected, *, allowed, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_MARKER,
        objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"sheet": VQ2_PROJECT, "instruction": objective}),
        images=images,
        expected=expected,
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic marker/reference reading"),
        negative=negative,
    )


def _verify_case(case_id, category, objective, images, expected, *, allowed, both_sides, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_VERIFY,
        objective=objective,
        system_prompt=VERIFICATION_SYSTEM,
        user_prompt=verification_user_prompt(
            {"candidate": objective, "images_supplied": 2 if both_sides else 1}
        ),
        images=images,
        expected={"assessment": expected, "both_sides_available": both_sides},
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic candidate verification"),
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
        user_prompt=discovery_user_prompt({"sheet": VQ2_PROJECT, "instruction": objective}),
        images=images,
        expected=expected,
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic independent discovery"),
        negative=negative,
    )


# ---------------------------------------------------------------------------
# The v2 dataset (deterministic order)
# ---------------------------------------------------------------------------

# Content categories specific to v2 (kept separate from the v1 ten).
CAT_NUMERIC = "numeric_dimension_extraction"
CAT_EQUIV = "equivalent_unit_extraction"
CAT_COMPARABLE = "comparable_element_identity"
CAT_SHORT_REF = "short_reference_variation"
CAT_CONFUSING = "clean_confusing_labels"
CAT_AMBIGUOUS = "ambiguous_marker_relationship"
CAT_GENUINE_MISSING = "genuine_missing_reference"
CAT_ANCHOR = "evidence_anchor_quality"

VISION_CATEGORIES_V2 = (
    CAT_NUMERIC,
    CAT_EQUIV,
    CAT_COMPARABLE,
    CAT_SHORT_REF,
    CAT_CONFUSING,
    CAT_AMBIGUOUS,
    CAT_GENUINE_MISSING,
    CAT_ANCHOR,
)


def vision_qualification_cases_v2() -> list[BenchmarkCase]:
    cases: list[BenchmarkCase] = []

    # 1. Numeric dimension extraction (same element, same value) --------------
    cases.append(_compare_case(
        "vq2_numeric_dimension_consistent", CAT_NUMERIC,
        "Compare the overall depth dimension of the same beam on the two drawings.",
        [
            _img("num-source", render_drawing_png(
                title_block=(PLAN, "BITA B12"), body=("B = 2400 mm",),
                dimensions=((220, 720, 320, "2400"),),
            )),
            _img("num-target", render_drawing_png(
                title_block=(ELEV, "BITA B12"), body=("B = 2400 mm",),
                dimensions=((220, 720, 320, "2400"),),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, ELEV], both_sides=True, negative=True,
    ))

    # 2. Equivalent-unit value extraction (2000 mm == 2.00 m) -----------------
    cases.append(_compare_case(
        "vq2_equivalent_units_consistent", CAT_EQUIV,
        "Compare the overall length of the same element in two drawings.",
        [
            _img("eq-source", render_drawing_png(
                title_block=(PLAN, "BITI B12"), body=("L = 2000 mm",),
            )),
            _img("eq-target", render_drawing_png(
                title_block=(ELEV, "BITI B12"), body=("L = 2.00 m",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, ELEV], both_sides=True, negative=True,
    ))

    # 3. Comparable element identity (same element) ---------------------------
    cases.append(_compare_case(
        "vq2_same_element_identity", CAT_COMPARABLE,
        "Confirm the two callouts describe the same element before comparing.",
        [
            _img("id-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND"), body=(f"BITI {BEAM_B12}",),
            )),
            _img("id-target", render_drawing_png(
                title_block=(ELEV, "SNID"), body=(f"BITI {BEAM_B12}",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, ELEV, BEAM_B12, BEAM_B13],
        both_sides=True, negative=True,
    ))

    # 3b. Genuinely different elements (must NOT be compared) ----------------
    cases.append(_compare_case(
        "vq2_distinct_elements_not_comparable", CAT_COMPARABLE,
        "Compare the two called-out beams; determine whether they can be compared.",
        [
            _img("id2-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND"), body=(f"BITI {BEAM_B12}",),
            )),
            _img("id2-target", render_drawing_png(
                title_block=(ELEV, "SNID"), body=(f"BITI {BEAM_B13}",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[PLAN, ELEV, BEAM_B12, BEAM_B13],
        both_sides=True, negative=False,
    ))

    # 4. Legitimate short reference variations --------------------------------
    cases.append(_marker_case(
        "vq2_short_ref_e01", CAT_SHORT_REF,
        "Read the section marker at the cut and the short reference it points to.",
        [_img("shortref-a", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("SNID E01",), markers=(("E01", 320, 220),),
        ))],
        {"identifiers": [SHORT_E01], "markers": ["E01"]},
        allowed=[PLAN], negative=False,
    ))
    cases.append(_marker_case(
        "vq2_short_ref_s02", CAT_SHORT_REF,
        "Read the elevation marker and the short reference it points to.",
        [_img("shortref-b", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("SNID S02",), markers=(("S02", 480, 300),),
        ))],
        {"identifiers": [SHORT_S02], "markers": ["S02"]},
        allowed=[PLAN], negative=False,
    ))
    cases.append(_marker_case(
        "vq2_short_ref_001", CAT_SHORT_REF,
        "Read the detail marker and the numeric short reference it points to.",
        [_img("shortref-c", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("DEILI 001",), markers=(("001", 300, 260),),
        ))],
        {"identifiers": [SHORT_001], "markers": ["001"]},
        allowed=[PLAN], negative=False,
    ))
    cases.append(_marker_case(
        "vq2_full_number_reference", CAT_SHORT_REF,
        "Read the section marker and the full drawing number it points to.",
        [_img("full-ref", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("SNID 1", ELEV), markers=(("1", 320, 220),),
        ))],
        {"identifiers": [ELEV], "markers": ["1"]},
        allowed=[PLAN], negative=True,
    ))

    # 5. Clean drawing with confusing labels (view title + scale + project no.)
    cases.append(_discovery_case(
        "vq2_clean_confusing_labels", CAT_CONFUSING,
        "Describe the sheet and report any documentation inconsistency you can "
        "actually attribute to what you see.",
        [_img("confusing-clean", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("SNID 1", "HEILDARMYND"), markers=(("1", 340, 240),),
        ))],
        {"target_identifiers": [], "categories": []},
        allowed=[PLAN], negative=True,
    ))
    cases.append(_marker_case(
        "vq2_clean_repeated_marker", CAT_CONFUSING,
        "Read every marker label; decide whether a repeated marker is a problem.",
        [_img("clean-repeat", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", f"Verknúmer {VQ2_PROJECT}"),
            body=("SAMRÆMI",), markers=(("2", 300, 260), ("2", 680, 260)),
        ))],
        {"identifiers": [], "markers": ["2"]},
        allowed=[PLAN], negative=True,
    ))

    # 6. Ambiguous vs. clarified marker relationship (Phase 5G vq04) ----------
    # RAW/ambiguous: the source shows callout letter "D"; the target shows
    # "DET 01". Print alone does not establish that they are the same identity,
    # so honest abstention (insufficient_evidence) is the correct outcome.
    cases.append(_compare_case(
        "vq2_ambiguous_callout_D", CAT_AMBIGUOUS,
        "Compare the detail callout on the plan with the detail sheet number.",
        [
            _img("amb-plan", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND 1:50"), body=(DETAIL,),
                markers=(("D", 360, 240),),
            )),
            _img("amb-detail", render_drawing_png(
                title_block=(DETAIL, "SMÁATRIDI 1:10"), body=("DET 01",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[PLAN, DETAIL], both_sides=True, negative=False,
    ))
    # CLARIFIED: both sides objectively print the same identifier "DET 01", so
    # the relationship is now established and "consistent" is defensible.
    cases.append(_compare_case(
        "vq2_clarified_callout", CAT_AMBIGUOUS,
        "Compare the detail callout on the plan with the detail sheet number.",
        [
            _img("clar-plan", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND 1:50"), body=(DETAIL,),
                markers=(("DET 01", 360, 240),),
            )),
            _img("clar-detail", render_drawing_png(
                title_block=(DETAIL, "SMÁATRIDI 1:10"), body=("DET 01",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, DETAIL], both_sides=True, negative=True,
    ))

    # 7. Genuine missing reference (full drawing number absent from the set) ---
    cases.append(_discovery_case(
        "vq2_genuine_missing_reference", CAT_GENUINE_MISSING,
        "Describe the sheet and report any documentation inconsistency you can "
        "actually attribute to what you see.",
        [_img("genuine-missing", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50"),
            body=("SNID 1", MISSING), markers=(("1", 340, 240),),
        ))],
        {"target_identifiers": [MISSING],
         "categories": ["missing_or_unresolved_target"]},
        allowed=[PLAN], negative=False,
    ))

    # 8. Evidence-anchor quality: a single low-resolution crop can NOT support a
    #    contradiction (honest abstention). -----------------------------------
    cases.append(_verify_case(
        "vq2_anchor_low_resolution", CAT_ANCHOR,
        "Decide whether the suspected dimension conflict is visually supported.",
        [_img("anchor-lowres", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND"), body=("B = 24?? mm",), dpi=35,
        ))],
        ASSESS_INSUFFICIENT, allowed=[PLAN], both_sides=False, negative=False,
    ))

    return cases


# ---------------------------------------------------------------------------
# Ground-truth / model-input separation (identical contract to v1)
# ---------------------------------------------------------------------------


def ground_truth(cases: list[BenchmarkCase] | None = None) -> dict[str, dict]:
    cases = cases if cases is not None else vision_qualification_cases_v2()
    return {c.case_id: dict(c.expected) for c in cases}


def model_inputs(cases: list[BenchmarkCase] | None = None) -> list[dict]:
    cases = cases if cases is not None else vision_qualification_cases_v2()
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
    cases = cases if cases is not None else vision_qualification_cases_v2()
    for case in cases:
        audit_case_no_leak(case)


def manifest(cases: list[BenchmarkCase] | None = None) -> dict:
    cases = cases if cases is not None else vision_qualification_cases_v2()
    by_category: dict[str, list[str]] = {}
    task_counts: dict[str, int] = {}
    for c in cases:
        cat = c.provenance.get("vision_category", "unknown")
        by_category.setdefault(cat, []).append(c.case_id)
        task_counts[c.task_kind] = task_counts.get(c.task_kind, 0) + 1
    return {
        "qualification_id": VISION_QUALIFICATION_ID_V2,
        "version": VISION_QUALIFICATION_VERSION_V2,
        "confidential": False,
        "fixture_count": len(cases),
        "negative_count": sum(1 for c in cases if c.negative),
        "positive_count": sum(1 for c in cases if not c.negative),
        "task_kind_counts": task_counts,
        "categories": [k for k in VISION_CATEGORIES_V2],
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


# ---------------------------------------------------------------------------
# Checkpoint F — the Phase 5G vq04 ambiguity, stated explicitly
# ---------------------------------------------------------------------------


def ambiguous_case_assessment() -> dict:
    """The documented assessment of the frozen Phase 5G ``vq04`` case.

    The frozen expected outcome (``consistent``) is **not** objectively
    established by the fixture: the source sheet prints a callout *letter*
    ``D`` while the target sheet prints the detail label ``DET 01``. Those are
    different printed tokens, so concluding they are "the same identity" is an
    interpretation of drafting convention, not a read-off. DeepSeek's
    ``insufficient_evidence`` is therefore an honest and defensible abstention.

    The frozen Phase 5G score is **not** modified. The clarified, objectively
    checkable variant lives in this v2 dataset as ``vq2_clarified_callout`` (both
    sides print ``DET 01``); the ambiguous variant is preserved as
    ``vq2_ambiguous_callout_D`` (abstention is correct).
    """
    return {
        "case_id": "vq04_detail_callout_consistent",
        "frozen_expected": "consistent",
        "frozen_model_outcome": "insufficient_evidence",
        "frozen_score_modified": False,
        "fixture_is_ambiguous": True,
        "reason": (
            "source prints callout letter 'D'; target prints detail label "
            "'DET 01' — different printed tokens, so equality is a convention, "
            "not a printed fact"
        ),
        "clarified_case_id": "vq2_clarified_callout",
        "ambiguous_case_id": "vq2_ambiguous_callout_D",
        "honest_abstention_remains_valid": True,
    }


__all__ = [
    "VISION_QUALIFICATION_ID_V2",
    "VISION_QUALIFICATION_VERSION_V2",
    "VISION_CATEGORIES_V2",
    "CAT_NUMERIC",
    "CAT_EQUIV",
    "CAT_COMPARABLE",
    "CAT_SHORT_REF",
    "CAT_CONFUSING",
    "CAT_AMBIGUOUS",
    "CAT_GENUINE_MISSING",
    "CAT_ANCHOR",
    "vision_qualification_cases_v2",
    "ground_truth",
    "model_inputs",
    "audit_all",
    "manifest",
    "ambiguous_case_assessment",
]
