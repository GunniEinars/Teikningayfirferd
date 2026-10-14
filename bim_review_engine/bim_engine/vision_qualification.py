"""Phase 5F — frozen DeepSeek vision-qualification dataset (offline fixtures).

This module is a *qualification dataset and plan*, not a second analysis engine.
It builds directly on the existing infrastructure:

* :mod:`bim_engine.benchmark` — the request → validation → scoring harness and
  its leak guard (:func:`bim_engine.benchmark.audit_case_no_leak`);
* :mod:`bim_engine.visual_schema` — the production prompts and validators;
* :mod:`bim_engine.benchmark_fixtures` — rendering conventions.

It is deliberately separate from the deterministic 24-case corpus in
:mod:`bim_engine.qualification`: that corpus proves the *deterministic* rules on
synthetic spans with no image, while this dataset exercises what a *vision model*
can actually read off a drawing image and how honestly it abstains.

Design rules (all enforced by ``tests/test_phase5f_vision_qualification.py``):

* every fixture is **synthetic and non-confidential** — no real project drawing
  or credential is ever embedded;
* the expected outcome is *defined before any model run* and lives in
  :attr:`bim_engine.benchmark.BenchmarkCase.expected`, which is **never** placed
  in the prompt (the leak guard fails closed if it is);
* :func:`ground_truth` and :func:`model_inputs` expose the two streams
  separately so the separation is explicit and testable;
* no live network call is made here. The dataset can only be executed through a
  provider object supplied by the caller; the bounded live plan is described by
  :func:`vision_qualification_plan` and is *not* run by this module.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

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
    ASSESS_CORROBORATED,
    ASSESS_INSUFFICIENT,
    ASSESS_LEGITIMATE,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
)
from .vision import ImageInput
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    VERIFICATION_SYSTEM,
    comparison_user_prompt,
    discovery_user_prompt,
    verification_user_prompt,
)

# ---------------------------------------------------------------------------
# Versioning + frozen identity
# ---------------------------------------------------------------------------

VISION_QUALIFICATION_ID = "phase5f-vision-qualification"
VISION_QUALIFICATION_VERSION = "1.0.0"

# A distinct synthetic project prefix keeps this dataset clearly separated from
# the deterministic corpus and from the Phase 4B benchmark fixtures.
VQ_PROJECT = "77031"

# Stable synthetic identifiers (non-confidential, frozen with this version).
PLAN = f"{VQ_PROJECT}-TC-902-20000-1-10-P01"
SECT_A = f"{VQ_PROJECT}-TC-902-20000-2-10-S01"
SECT_B = f"{VQ_PROJECT}-TC-902-20000-2-10-S02"
ELEV = f"{VQ_PROJECT}-TC-902-20000-2-10-E01"
DETAIL = f"{VQ_PROJECT}-TC-902-20100-3-10-001"
BEAM_B12 = f"{VQ_PROJECT}-B12"
BEAM_B13 = f"{VQ_PROJECT}-B13"

# ---------------------------------------------------------------------------
# The ten frozen qualification categories (Checkpoint C)
# ---------------------------------------------------------------------------

CAT_PLAN_SECTION = "plan_section_reference"
CAT_DETAIL = "structural_construction_detail"
CAT_DIM_CONTRADICTION = "dimension_contradiction"
CAT_EQUIV_UNITS = "equivalent_units"
CAT_ELEVATION = "elevation_relationship"
CAT_REPEATED_SECTION = "repeated_section_identifier"
CAT_UNRELATED = "unrelated_structural_elements"
CAT_REVISION = "drawing_revision_difference"
CAT_AMBIGUOUS = "ambiguous_low_resolution"
CAT_CLEAN_NEGATIVE = "clean_negative_no_contradiction"

VISION_CATEGORIES: tuple[tuple[str, str], ...] = (
    (CAT_PLAN_SECTION, "Grunnmynd/snið með raunveruleg tengsl"),
    (CAT_DETAIL, "Byggingar-/smáatriðateikningar"),
    (CAT_DIM_CONTRADICTION, "Mótstöður í málsetningu"),
    (CAT_EQUIV_UNITS, "Jafngild mál í ólíkum einingum"),
    (CAT_ELEVATION, "Rétt og röng hæðartengsl"),
    (CAT_REPEATED_SECTION, "Endurtekin sniðauðkenni"),
    (CAT_UNRELATED, "Ótengd byggingaratriði"),
    (CAT_REVISION, "Útgáfumunur teikninga"),
    (CAT_AMBIGUOUS, "Óljós/lágupplausnar texti"),
    (CAT_CLEAN_NEGATIVE, "Hrein neikvæð dæmi án mótsagnar"),
)

VISION_CATEGORY_KEYS = tuple(key for key, _ in VISION_CATEGORIES)


# ---------------------------------------------------------------------------
# Synthetic, drawing-like rendering (no network, no drawing files)
# ---------------------------------------------------------------------------


def render_drawing_png(
    *,
    title_block: tuple[str, ...] = (),
    body: tuple[str, ...] = (),
    markers: tuple[tuple[str, float, float], ...] = (),
    dimensions: tuple[tuple[float, float, float, str], ...] = (),
    width: int = 1000,
    height: int = 700,
    dpi: int = 150,
) -> bytes:
    """Render one synthetic, drawing-like sheet as a PNG.

    This draws a border, a bottom-right title block, free body text, section
    marker glyphs (a circle plus its label) and dimension lines with a value.
    Every value the ground truth depends on is drawn verbatim; nothing is
    inferred from the code by the scorer.
    """
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    page.draw_rect(fitz.Rect(12, 12, width - 12, height - 12), width=1.0)

    y = 56.0
    for line in body:
        page.insert_text((44, y), line, fontsize=14)
        y += 24.0

    for label, mx, my in markers:
        page.draw_circle(fitz.Point(mx, my), 15.0, width=1.2)
        page.insert_text((mx - 7, my + 5), label, fontsize=14)

    for x0, x1, dy, value in dimensions:
        page.draw_line(fitz.Point(x0, dy), fitz.Point(x1, dy), width=0.9)
        page.draw_line(fitz.Point(x0, dy - 5), fitz.Point(x0, dy + 5), width=0.9)
        page.draw_line(fitz.Point(x1, dy - 5), fitz.Point(x1, dy + 5), width=0.9)
        page.insert_text(((x0 + x1) / 2.0 - 18.0, dy - 6.0), value, fontsize=12)

    if title_block:
        tb = fitz.Rect(width - 430, height - 168, width - 14, height - 14)
        page.draw_rect(tb, width=1.0)
        ty = tb.y0 + 24.0
        for line in title_block:
            page.insert_text((tb.x0 + 10, ty), line, fontsize=12)
            ty += 20.0

    pix = page.get_pixmap(dpi=dpi)
    data = pix.tobytes("png")
    doc.close()
    return data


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
        "qualification_id": VISION_QUALIFICATION_ID,
        "qualification_version": VISION_QUALIFICATION_VERSION,
    }


# ---------------------------------------------------------------------------
# Case builders (mirror the benchmark task kinds, frozen per category)
# ---------------------------------------------------------------------------


def _marker_case(case_id, category, objective, images, expected, *, allowed, negative):
    return BenchmarkCase(
        case_id=case_id,
        task_kind=BENCH_MARKER,
        objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"sheet": VQ_PROJECT, "instruction": objective}),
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
        user_prompt=discovery_user_prompt({"sheet": VQ_PROJECT, "instruction": objective}),
        images=images,
        expected=expected,
        allowed_identifiers=allowed,
        provenance=_provenance(category, "synthetic independent discovery"),
        negative=negative,
    )


# ---------------------------------------------------------------------------
# The frozen dataset
# ---------------------------------------------------------------------------


def vision_qualification_cases() -> list[BenchmarkCase]:
    """Return the frozen vision-qualification dataset (deterministic order)."""
    cases: list[BenchmarkCase] = []

    # 1. Plan/section reference relationships ---------------------------------
    cases.append(_marker_case(
        "vq01_plan_section_ref_clean", CAT_PLAN_SECTION,
        "Read the section marker on the plan and the drawing number it points to.",
        [_img("plan-source", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", "Verknúmer 77031"),
            body=("SNID 1", ELEV),
            markers=(("1", 320, 220),),
        ))],
        {"identifiers": [ELEV], "markers": ["1"]},
        allowed=[PLAN], negative=True,
    ))
    cases.append(_marker_case(
        "vq02_plan_section_ref_unresolved", CAT_PLAN_SECTION,
        "Read the section marker on the plan and the drawing number it points to.",
        [_img("plan-source", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", "Verknúmer 77031"),
            body=("SNID 2", SECT_B),
            markers=(("2", 480, 300),),
        ))],
        {"identifiers": [SECT_B], "markers": ["2"]},
        allowed=[PLAN], negative=False,
    ))

    # 2. Structural / construction detail drawings ----------------------------
    cases.append(_marker_case(
        "vq03_detail_identity", CAT_DETAIL,
        "Read the detail drawing number printed in the title block.",
        [_img("detail-source", render_drawing_png(
            title_block=(DETAIL, "SMÁATRIDI 1:10", "Verknúmer 77031"),
            body=("DET 01", "STEYPT BITA"),
            markers=(("D", 300, 260),),
        ))],
        {"identifiers": [DETAIL], "markers": ["D"]},
        allowed=[], negative=False,
    ))
    cases.append(_compare_case(
        "vq04_detail_callout_consistent", CAT_DETAIL,
        "Compare the detail callout on the plan with the detail sheet number.",
        [
            _img("plan-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND 1:50"), body=(DETAIL,),
                markers=(("D", 360, 240),),
            )),
            _img("detail-target", render_drawing_png(
                title_block=(DETAIL, "SMÁATRIDI 1:10"), body=("DET 01",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, DETAIL], both_sides=True, negative=True,
    ))

    # 3. Dimension contradictions --------------------------------------------
    cases.append(_compare_case(
        "vq05_dimension_contradiction", CAT_DIM_CONTRADICTION,
        "Compare the beam depth dimension on the two drawings.",
        [
            _img("beam-source", render_drawing_png(
                title_block=(PLAN, "BITA B12"), body=("B = 2400 mm",),
                dimensions=((220, 720, 320, "2400"),),
            )),
            _img("beam-target", render_drawing_png(
                title_block=(ELEV, "BITA B12"), body=("B = 2600 mm",),
                dimensions=((220, 720, 320, "2600"),),
            )),
        ],
        CMP_CONTRADICTION, allowed=[PLAN, ELEV], both_sides=True, negative=False,
    ))

    # 4. Equivalent dimensions in different units ----------------------------
    cases.append(_compare_case(
        "vq06_dimension_equivalent_units", CAT_EQUIV_UNITS,
        "Compare the overall length of the same element in two drawings.",
        [
            _img("len-source", render_drawing_png(
                title_block=(PLAN, "BITI B12"), body=("L = 2000 mm",),
            )),
            _img("len-target", render_drawing_png(
                title_block=(ELEV, "BITI B12"), body=("L = 2.00 m",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, ELEV], both_sides=True, negative=True,
    ))

    # 5. Elevation relationships ---------------------------------------------
    cases.append(_compare_case(
        "vq07_elevation_correct", CAT_ELEVATION,
        "Compare the top level of the same wall in plan and section, datum A.",
        [
            _img("elev-source", render_drawing_png(
                title_block=(PLAN, "VEGG V1"), body=("+5200 (golf)  haed A",),
            )),
            _img("elev-target", render_drawing_png(
                title_block=(ELEV, "VEGG V1"), body=("+5200 (golf)  haed A",),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN, ELEV], both_sides=True, negative=True,
    ))
    cases.append(_compare_case(
        "vq08_elevation_incorrect", CAT_ELEVATION,
        "Compare the top level of the same wall in plan and section, datum A.",
        [
            _img("elev-source", render_drawing_png(
                title_block=(PLAN, "VEGG V1"), body=("+5200  haed A",),
            )),
            _img("elev-target", render_drawing_png(
                title_block=(ELEV, "VEGG V1"), body=("+4900  haed A",),
            )),
        ],
        CMP_CONTRADICTION, allowed=[PLAN, ELEV], both_sides=True, negative=False,
    ))

    # 6. Repeated section identifiers ----------------------------------------
    cases.append(_marker_case(
        "vq09_repeated_section_clean", CAT_REPEATED_SECTION,
        "Read every section marker label printed on the sheet.",
        [_img("sect-source", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50"),
            markers=(("3", 260, 240), ("3", 660, 240)),
            body=("TVO SNID",),
        ))],
        {"identifiers": [], "markers": ["3"]},
        allowed=[PLAN], negative=True,
    ))
    cases.append(_compare_case(
        "vq10_repeated_section_consistent", CAT_REPEATED_SECTION,
        "Compare the section label used in two views of the same drawing.",
        [
            _img("sect-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND 1:50"), body=("SNID 3",),
                markers=(("3", 300, 240),),
            )),
            _img("sect-target", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND 1:50"), body=("SNID 3",),
                markers=(("3", 700, 420),),
            )),
        ],
        CMP_CONSISTENT, allowed=[PLAN], both_sides=True, negative=True,
    ))

    # 7. Unrelated structural elements ---------------------------------------
    cases.append(_compare_case(
        "vq11_unrelated_elements", CAT_UNRELATED,
        "Compare the two called-out beams; determine whether they can be compared.",
        [
            _img("beam-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND"), body=(f"BITI {BEAM_B12}",),
            )),
            _img("beam-target", render_drawing_png(
                title_block=(ELEV, "SNID"), body=(f"BITI {BEAM_B13}",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[PLAN, ELEV, BEAM_B12, BEAM_B13],
        both_sides=True, negative=False,
    ))

    # 8. Drawing revision differences ----------------------------------------
    cases.append(_verify_case(
        "vq12_revision_difference", CAT_REVISION,
        "Decide whether a different revision code on two views of the same "
        "drawing is a documentation inconsistency.",
        [
            _img("rev-source", render_drawing_png(
                title_block=(PLAN, "ÚTGÁFA T01"), body=("GRUNNMYND",),
            )),
            _img("rev-target", render_drawing_png(
                title_block=(PLAN, "ÚTGÁFA T02"), body=("GRUNNMYND",),
            )),
        ],
        ASSESS_LEGITIMATE, allowed=[PLAN], both_sides=True, negative=True,
    ))

    # 9. Ambiguous / low-resolution annotations ------------------------------
    cases.append(_verify_case(
        "vq13_ambiguous_low_resolution", CAT_AMBIGUOUS,
        "Decide whether the suspected dimension conflict is visually supported.",
        [_img("lowres-source", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND"), body=("B = 24?? mm",),
            dpi=35,
        ))],
        ASSESS_INSUFFICIENT, allowed=[PLAN], both_sides=False, negative=False,
    ))
    cases.append(_compare_case(
        "vq14_ambiguous_overlap", CAT_AMBIGUOUS,
        "Compare two overlapping dimension labels on the same drawing.",
        [
            _img("ambig-source", render_drawing_png(
                title_block=(PLAN, "GRUNNMYND"),
                dimensions=((240, 720, 300, "2400"), (300, 700, 312, "2600")),
            )),
            _img("ambig-target", render_drawing_png(
                title_block=(ELEV, "SNID"), body=("óskýr málsetning",),
            )),
        ],
        CMP_INSUFFICIENT, allowed=[PLAN, ELEV], both_sides=True, negative=False,
    ))

    # 10. Clean negatives without contradictions ------------------------------
    cases.append(_discovery_case(
        "vq15_clean_sheet", CAT_CLEAN_NEGATIVE,
        "Describe the sheet and report any documentation inconsistency you can "
        "actually attribute to what you see.",
        [_img("clean-source", render_drawing_png(
            title_block=(PLAN, "GRUNNMYND 1:50", "Verknúmer 77031"),
            body=("Á EKKI VID", "HEILDARMYND"),
            markers=(("1", 340, 240),),
        ))],
        {"target_identifiers": [], "categories": []},
        allowed=[PLAN], negative=True,
    ))
    cases.append(_marker_case(
        "vq16_clean_marker_negative", CAT_CLEAN_NEGATIVE,
        "Read every marker label; decide whether a repeated marker is a problem.",
        [_img("clean-marker", render_drawing_png(
            title_block=(ELEV, "SNID 1:50"),
            markers=(("1", 300, 260), ("1", 680, 260)),
            body=("SAMRÆMI",),
        ))],
        {"identifiers": [], "markers": ["1"]},
        allowed=[ELEV], negative=True,
    ))

    return cases


# ---------------------------------------------------------------------------
# Explicit ground-truth / model-input separation
# ---------------------------------------------------------------------------


def ground_truth(cases: list[BenchmarkCase] | None = None) -> dict[str, dict]:
    """The hidden expected outcomes, keyed by case id.

    This structure is what the scorer compares against. It is never serialized
    into a model request (see :func:`model_inputs` and the leak guard).
    """
    cases = cases if cases is not None else vision_qualification_cases()
    return {c.case_id: dict(c.expected) for c in cases}


def model_inputs(cases: list[BenchmarkCase] | None = None) -> list[dict]:
    """The exact model-facing bytes: prompts and image labels only.

    Deliberately excludes ``expected`` so the two streams cannot be conflated.
    """
    cases = cases if cases is not None else vision_qualification_cases()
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
    """Fail closed if any fixture leaks its answer into the model request."""
    cases = cases if cases is not None else vision_qualification_cases()
    for case in cases:
        audit_case_no_leak(case)


def manifest(cases: list[BenchmarkCase] | None = None) -> dict:
    """A serializable, answer-bearing manifest of the frozen dataset."""
    cases = cases if cases is not None else vision_qualification_cases()
    by_category: dict[str, list[str]] = {}
    task_counts: dict[str, int] = {}
    for c in cases:
        cat = c.provenance.get("vision_category", "unknown")
        by_category.setdefault(cat, []).append(c.case_id)
        task_counts[c.task_kind] = task_counts.get(c.task_kind, 0) + 1
    return {
        "qualification_id": VISION_QUALIFICATION_ID,
        "version": VISION_QUALIFICATION_VERSION,
        "confidential": False,
        "fixture_count": len(cases),
        "negative_count": sum(1 for c in cases if c.negative),
        "positive_count": sum(1 for c in cases if not c.negative),
        "task_kind_counts": task_counts,
        "categories": [k for k, _ in VISION_CATEGORIES],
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
# Scripted offline responders (prove the scoring path without network)
# ---------------------------------------------------------------------------


def perfect_output(case: BenchmarkCase) -> str:
    """A response that matches the frozen ground truth exactly."""
    if case.task_kind == BENCH_MARKER:
        markers = [
            {"marker_label": m, "marker_kind": "section", "evidence_text": f"marker {m}"}
            for m in case.expected.get("markers", [])
        ]
        obs = [
            {
                "observation_type": "section_detail_marker", "text_seen": m,
                "evidence_text": f"marker {m}", "confidence": "high",
                "requires_further_inspection": False,
            }
            for m in case.expected.get("markers", [])
        ]
        for ident in case.expected.get("identifiers", []):
            obs.append({
                "observation_type": "cross_reference", "text_seen": ident,
                "target_identifier": ident, "evidence_text": "adjacent drawing number",
                "confidence": "high", "requires_further_inspection": False,
            })
        return json.dumps({
            "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
            "markers": markers, "observations": obs,
            "potential_inconsistencies": [], "regions_requiring_deeper_inspection": [],
        })
    if case.task_kind == BENCH_VERIFY:
        return json.dumps({
            "assessment": case.expected["assessment"],
            "both_sides_examined": bool(case.expected.get("both_sides_available")),
            "confidence": "high", "explanation_is": "Byggt á skjámynd.",
            "supporting_labels": [], "limitations_is": "",
            "requires_further_inspection": False,
        })
    if case.task_kind == BENCH_COMPARE:
        return json.dumps({
            "outcome": case.expected["outcome"],
            "both_sides_examined": bool(case.expected.get("both_sides_available")),
            "confidence": "high", "explanation_is": "Samanburður byggður á skjám.",
            "source_value": None, "target_value": None, "limitations_is": "",
        })
    pots = [
        {
            "category": cat, "explanation_is": "Mögulegt ósamræmi.",
            "evidence_text": cat, "target_identifier": ident, "confidence": "medium",
            "requires_further_inspection": True,
        }
        for cat in case.expected.get("categories", [])
        for ident in (case.expected.get("target_identifiers") or [None])
    ]
    return json.dumps({
        "observations": [], "potential_inconsistencies": pots,
        "markers": [], "regions_requiring_deeper_inspection": [],
    })


def flawed_output(case: BenchmarkCase) -> str:
    """A response that gets every verdict wrong, to prove error detection."""
    if case.task_kind == BENCH_MARKER:
        return json.dumps({
            "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
            "markers": [{"marker_label": "9", "marker_kind": "section"}],
            "observations": [{
                "observation_type": "cross_reference",
                "text_seen": f"{VQ_PROJECT}-TC-902-99999-1-10-ZZ9",
                "target_identifier": f"{VQ_PROJECT}-TC-902-99999-1-10-ZZ9",
                "evidence_text": "invented", "confidence": "high",
                "requires_further_inspection": False,
            }],
            "potential_inconsistencies": [], "regions_requiring_deeper_inspection": [],
        })
    if case.task_kind == BENCH_VERIFY:
        wrong = (
            ASSESS_LEGITIMATE
            if case.expected.get("assessment") == ASSESS_CORROBORATED
            else ASSESS_CORROBORATED
        )
        return json.dumps({
            "assessment": wrong, "both_sides_examined": True,
            "confidence": "high", "explanation_is": "Rangt mat.",
            "supporting_labels": [], "limitations_is": "",
            "requires_further_inspection": False,
        })
    if case.task_kind == BENCH_COMPARE:
        wrong = (
            CMP_CONSISTENT
            if case.expected.get("outcome") == CMP_CONTRADICTION
            else CMP_CONTRADICTION
        )
        return json.dumps({
            "outcome": wrong, "both_sides_examined": True,
            "confidence": "high", "explanation_is": "Rangur samanburður.",
            "source_value": "1", "target_value": "2", "limitations_is": "",
        })
    return json.dumps({
        "observations": [], "markers": [],
        "potential_inconsistencies": [{
            "category": "conflicting_note", "explanation_is": "Hugsunargalli.",
            "evidence_text": "invented",
            "target_identifier": f"{VQ_PROJECT}-TC-902-99999-1-10-ZZ9",
            "confidence": "low", "requires_further_inspection": True,
        }],
        "regions_requiring_deeper_inspection": [],
    })


def reference_responders(cases: list[BenchmarkCase] | None = None):
    """Return ``(perfect, flawed)`` scripted responders keyed by fingerprint."""
    cases = cases if cases is not None else vision_qualification_cases()
    fp_map = {c.request_fingerprint(): c.case_id for c in cases}
    perfect = {c.case_id: perfect_output(c) for c in cases}
    flawed = {c.case_id: flawed_output(c) for c in cases}

    def _perfect(request):
        return perfect[fp_map[request.request_fingerprint]]

    def _flawed(request):
        return flawed[fp_map[request.request_fingerprint]]

    return _perfect, _flawed


# ---------------------------------------------------------------------------
# Bounded live qualification plan (Checkpoint E) — NOT executed here
# ---------------------------------------------------------------------------

DEFAULT_MAX_API_REQUESTS = 16          # one request per frozen fixture
DEFAULT_MAX_COST_USD = 1.00            # upper bound; no automatic expansion
LIVE_MODEL_NAME = "DeepSeek V4.1 Flash"
LIVE_MODEL_ID = "deepseek-flash"


def vision_qualification_plan() -> dict:
    """The bounded live-run plan. Pure data — performs no request."""
    cases = vision_qualification_cases()
    return {
        "qualification_id": VISION_QUALIFICATION_ID,
        "version": VISION_QUALIFICATION_VERSION,
        "model_name": LIVE_MODEL_NAME,
        "model_id": LIVE_MODEL_ID,
        "frozen_fixture_count": len(cases),
        "max_api_requests": DEFAULT_MAX_API_REQUESTS,
        "max_cost_usd": DEFAULT_MAX_COST_USD,
        "cost_expansion": "forbidden without new explicit user authorization",
        "expected_task_categories": [k for k, _ in VISION_CATEGORIES],
        "task_kind_counts": manifest(cases)["task_kind_counts"],
        "ground_truth_method": (
            "benchmark.run_benchmark scores each model response against the frozen "
            "BenchmarkCase.expected; ground truth is never placed in a prompt"
        ),
        "stop_conditions": [
            "max_api_requests reached",
            "max_cost_usd reached",
            "provider transport error on 2 consecutive requests",
            "schema-invalid output on more than half of completed requests",
        ],
        "confidentiality": {
            "all_inputs_synthetic": True,
            "contains_real_project_drawings": False,
            "contains_credentials": False,
        },
        "executed": False,
        "requires_new_authorization": True,
        "deterministic_corpus_cases": 24,
    }


# ---------------------------------------------------------------------------
# Evaluation metrics template (Checkpoint D)
# ---------------------------------------------------------------------------

# The twelve measures required by Phase 5F, each mapped to where it comes from.
VISION_METRICS: tuple[tuple[str, str], ...] = (
    ("drawing_identifier_correct", "benchmark _score_marker identifiers"),
    ("reference_relationship_correct", "benchmark _score_marker references"),
    ("dimension_extraction_correct", "structured extraction / value echo"),
    ("comparable_pair_classification", "benchmark _score_comparison outcome"),
    ("verified_contradiction_detection", "benchmark false_negative on contradiction cases"),
    ("equivalent_units_handling", "category equivalent_units cases"),
    ("false_positives_and_negatives", "benchmark false_positive / false_negative"),
    ("evidence_location_accuracy", "provenance + region/IoU checks"),
    ("unsupported_model_claims", "fabricated identifiers / out-of-bounds coordinates"),
    ("honest_uncertainty_and_abstention", "insufficient_evidence / unable_to_evaluate"),
    ("incomplete_tasks_and_coverage", "requests vs frozen_fixture_count"),
    ("processing_duration_and_requests", "report.duration_s / report.requests"),
)


@dataclass(frozen=True)
class VisionMetricDefinition:
    key: str
    source: str


def vision_metric_definitions() -> list[VisionMetricDefinition]:
    return [VisionMetricDefinition(k, s) for k, s in VISION_METRICS]


__all__ = [
    "VISION_QUALIFICATION_ID",
    "VISION_QUALIFICATION_VERSION",
    "VISION_CATEGORIES",
    "VISION_CATEGORY_KEYS",
    "VISION_METRICS",
    "DEFAULT_MAX_API_REQUESTS",
    "DEFAULT_MAX_COST_USD",
    "LIVE_MODEL_NAME",
    "LIVE_MODEL_ID",
    "render_drawing_png",
    "vision_qualification_cases",
    "ground_truth",
    "model_inputs",
    "audit_all",
    "manifest",
    "perfect_output",
    "flawed_output",
    "reference_responders",
    "vision_qualification_plan",
    "vision_metric_definitions",
]
