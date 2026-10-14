"""Benchmark fixtures: synthetic cases, scripted responders, live case builder.

Synthetic cases are clearly labelled synthetic. They exist to prove the scoring
harness and the request/validation path deterministically, including negative
cases (a repeated marker number that is *not* a discrepancy) and a fabricated
identifier planted by the flawed responder.

The live builder turns real, already-indexed drawing pages into extraction cases
whose ground truth is the persisted drawing identity — a source-backed fact the
model must read off the image. It never fabricates a "correct" answer.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .benchmark import (
    BENCH_COMPARE,
    BENCH_DISCOVERY,
    BENCH_MARKER,
    BENCH_VERIFY,
    BenchmarkCase,
)
from .constants import (
    ASSESS_CORROBORATED,
    ASSESS_LEGITIMATE,
    ASSESS_PLAUSIBLE,
    ASSESS_INSUFFICIENT,
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    COMPARISON_TYPE_DRAWING_VIEW,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_INSUFFICIENT,
    DCMP_NOT_COMPARABLE,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_NOT_CROSS_CHECKED,
    DISAGREE_UNSUPPORTED,
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_QUARANTINED,
    VTASK_PAGE_OVERVIEW,
)
from .profiles import norm_identifier
from .vision import ImageInput
from .visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    VERIFICATION_SYSTEM,
    comparison_user_prompt,
    discovery_user_prompt,
    verification_user_prompt,
)

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
A42 = "77031-TC-902-20000-1-10-A42"
MISSING = "77031-TC-902-20200-3-10-001"
FABRICATED = "77031-TC-902-99999-1-10-ZZ9"


# ---------------------------------------------------------------------------
# Synthetic image generation (no network, no drawing files)
# ---------------------------------------------------------------------------


def render_text_png(lines: list[str], *, width: int = 700, height: int = 420, dpi: int = 150) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    y = 70
    for line in lines:
        page.insert_text((40, y), line, fontsize=16)
        y += 36
    pix = page.get_pixmap(dpi=dpi)
    data = pix.tobytes("png")
    doc.close()
    return data


def _img(label: str, lines: list[str]) -> ImageInput:
    return ImageInput(
        media_type="image/png", data=render_text_png(lines), label=label,
        page_uid=label, detail="high",
    )


# ---------------------------------------------------------------------------
# Synthetic cases + reference outputs
# ---------------------------------------------------------------------------


def _marker_case(case_id, objective, lines, expected, *, allowed, negative=False):
    # Note: the expected drawing identity is NEVER placed in the prompt. Only the
    # reading objective is sent; ground truth lives solely in ``expected`` and is
    # used for scoring/validation. ``allowed`` likewise never enters the prompt.
    case = BenchmarkCase(
        case_id=case_id, task_kind=BENCH_MARKER, objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt(
            {"sheet": "synthetic fixture", "instruction": objective}
        ),
        images=[_img(case_id, lines)], expected=expected, allowed_identifiers=allowed,
        provenance={"source": "synthetic", "engineer_verified": False,
                    "evidence": "rendered synthetic fixture", "label_provenance": "synthetic"},
        negative=negative,
    )
    return case


def _verify_case(case_id, objective, expected, *, both_sides, negative=False, lines=None):
    return BenchmarkCase(
        case_id=case_id, task_kind=BENCH_VERIFY, objective=objective,
        system_prompt=VERIFICATION_SYSTEM,
        user_prompt=verification_user_prompt(
            {"candidate": objective, "images_supplied": 1 if not both_sides else 2}
        ),
        images=[_img(case_id, lines or ["candidate region"])],
        expected={"assessment": expected, "both_sides_available": both_sides},
        allowed_identifiers=[A41, ZZ1],
        provenance={"source": "synthetic", "engineer_verified": False,
                    "evidence": "synthetic candidate scenario", "label_provenance": "synthetic"},
        negative=negative,
    )


def _compare_case(case_id, objective, expected, *, both_sides):
    return BenchmarkCase(
        case_id=case_id, task_kind=BENCH_COMPARE, objective=objective,
        system_prompt=COMPARISON_SYSTEM,
        user_prompt=comparison_user_prompt({"relation": objective}),
        images=[_img(case_id, ["source", "target"])],
        expected={"outcome": expected, "both_sides_available": both_sides},
        allowed_identifiers=[A41, A42],
        provenance={"source": "synthetic", "engineer_verified": False,
                    "evidence": "synthetic two-sided comparison", "label_provenance": "synthetic"},
    )


def _struct_comp(
    case_id,
    objective,
    *,
    source,
    target,
    comparison_type,
    deterministic_outcome,
    disagreement,
    model_outcome,
    model_source_value=None,
    model_target_value=None,
    both_sides_examined=True,
    check_extraction=False,
    negative=False,
):
    """A structured deterministic-comparison case.

    The ground-truth labels (deterministic outcome / disagreement) live in
    ``expected`` and the model's scripted verdict lives in ``model_echo``; neither
    is ever placed in the prompt.
    """
    return BenchmarkCase(
        case_id=case_id, task_kind=BENCH_COMPARE, objective=objective,
        system_prompt=COMPARISON_SYSTEM,
        user_prompt=comparison_user_prompt({"relation": objective}),
        images=[_img(case_id, ["source", "target"])],
        expected={
            "outcome": model_outcome,
            "both_sides_available": True,
            "deterministic_outcome": deterministic_outcome,
            "disagreement": disagreement,
            "check_extraction": check_extraction,
        },
        observations={
            "comparison_type": comparison_type,
            "source": source,
            "target": target,
        },
        model_echo={
            "outcome": model_outcome, "both_sides_examined": both_sides_examined,
            "source_value": model_source_value, "target_value": model_target_value,
        },
        allowed_identifiers=[A41, ZZ1],
        provenance={"source": "synthetic", "engineer_verified": False,
                    "evidence": "synthetic structured comparison",
                    "label_provenance": "independently labelled synthetic"},
        negative=negative,
    )


def comparison_cases() -> list[BenchmarkCase]:
    """Independently labelled synthetic comparison cases (Phase 4C.1 §7).

    They cover false-consistency and false-conflict directions and, crucially,
    separate extraction accuracy from comparison and verdict accuracy. The
    synthetic contradictions stay explicitly labelled synthetic.
    """
    ident_a = "77031-TC-902-20000-1-10-A43"
    ident_b = "77031-TC-902-20000-1-10-A44"
    return [
        # Correct extraction, WRONG final consistency verdict (the Phase 4C bug).
        _struct_comp(
            "struct_same_element_diff_dimension",
            "Same element, one property, two different dimensions.",
            source={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "200", "unit": "mm",
                    "element_identifier": "beam:B12", "property_name": "width",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "250", "unit": "mm",
                    "element_identifier": "beam:B12", "property_name": "width",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_NUMERIC,
            deterministic_outcome=DCMP_DIFFERENT,
            disagreement=DISAGREE_MODEL_VS_EVIDENCE,
            model_outcome=CMP_CONSISTENT,
            model_source_value="200", model_target_value="250",
            check_extraction=True,
        ),
        # Same element, equivalent values in different units -> legitimate.
        _struct_comp(
            "struct_equivalent_units",
            "Same property expressed in millimetres and metres.",
            source={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "2000 mm", "unit": "mm",
                    "element_identifier": "col:C4", "property_name": "height",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "2 m", "unit": "m",
                    "element_identifier": "col:C4", "property_name": "height",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_NUMERIC,
            deterministic_outcome=DCMP_EQUAL,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONSISTENT,
            model_source_value="2000 mm", model_target_value="2 m",
            check_extraction=True, negative=True,
        ),
        # Different elements -> not comparable; the model must not call conflict.
        _struct_comp(
            "struct_different_elements",
            "Two different elements with different dimensions.",
            source={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "200", "unit": "mm",
                    "element_identifier": "beam:B12", "property_name": "width",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "250", "unit": "mm",
                    "element_identifier": "beam:B13", "property_name": "width",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_NUMERIC,
            deterministic_outcome=DCMP_NOT_COMPARABLE,
            disagreement=DISAGREE_UNSUPPORTED,
            model_outcome=CMP_CONTRADICTION,
        ),
        # Different elevation datums -> not comparable.
        _struct_comp(
            "struct_different_datums",
            "Two levels quoted against different elevation datums.",
            source={"comparison_type": COMPARISON_TYPE_ELEVATION,
                    "observed_label": "+5200", "datum": "A",
                    "element_identifier": "slab:S1", "property_name": "top_level",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_ELEVATION,
                    "observed_label": "+5200", "datum": "B",
                    "element_identifier": "slab:S1", "property_name": "top_level",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_ELEVATION,
            deterministic_outcome=DCMP_NOT_COMPARABLE,
            disagreement=DISAGREE_UNSUPPORTED,
            model_outcome=CMP_CONSISTENT,
        ),
        # Legitimately repeated section number in different local views.
        _struct_comp(
            "struct_repeated_section_number",
            "Section number 3 appears in two independent local views.",
            source={"comparison_type": COMPARISON_TYPE_SECTION_DETAIL,
                    "observed_label": "3", "view_context": "wall elevation row 1",
                    "element_identifier": "ref:sec-1", "property_name": "section_number",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_SECTION_DETAIL,
                    "observed_label": "3", "view_context": "wall elevation row 2",
                    "element_identifier": "ref:sec-1", "property_name": "section_number",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_SECTION_DETAIL,
            deterministic_outcome=DCMP_EQUAL,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONSISTENT,
            negative=True,
        ),
        # Same reference identifier associated with different local views.
        _struct_comp(
            "struct_same_ref_different_views",
            "One reference identifier used in two local views.",
            source={"comparison_type": COMPARISON_TYPE_REFERENCE_TARGET,
                    "observed_label": ZZ1, "view_context": "view A",
                    "element_identifier": "ref:x", "property_name": "referenced_target",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_REFERENCE_TARGET,
                    "observed_label": ZZ1, "view_context": "view B",
                    "element_identifier": "ref:x", "property_name": "referenced_target",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
            deterministic_outcome=DCMP_EQUAL,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONSISTENT,
            negative=True,
        ),
        # Genuinely conflicting drawing references -> verified contradiction.
        _struct_comp(
            "struct_conflicting_refs",
            "One reference resolves to two different target drawings.",
            source={"comparison_type": COMPARISON_TYPE_REFERENCE_TARGET,
                    "observed_label": ident_a,
                    "element_identifier": "ref:y", "property_name": "referenced_target",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_REFERENCE_TARGET,
                    "observed_label": ident_b,
                    "element_identifier": "ref:y", "property_name": "referenced_target",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
            deterministic_outcome=DCMP_DIFFERENT,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONTRADICTION,
        ),
        # Incorrectly transcribed short section label -> verified difference.
        _struct_comp(
            "struct_mistranscribed_short_section",
            "Short section labels 5 and 8 for the same reference.",
            source={"comparison_type": COMPARISON_TYPE_SECTION_DETAIL,
                    "observed_label": "5",
                    "element_identifier": "ref:s", "property_name": "section_number",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_SECTION_DETAIL,
                    "observed_label": "8",
                    "element_identifier": "ref:s", "property_name": "section_number",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_SECTION_DETAIL,
            deterministic_outcome=DCMP_DIFFERENT,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONTRADICTION,
        ),
        # Low-resolution fabricated fragment -> insufficient; conflict is FALSE.
        _struct_comp(
            "struct_overview_fragment",
            "A dimension read only from an overview fragment.",
            source={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "300", "unit": "mm",
                    "element_identifier": "dim:d1", "property_name": "length",
                    "evidence_level": OBS_EVIDENCE_QUARANTINED},
            target={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "450", "unit": "mm",
                    "element_identifier": "dim:d1", "property_name": "length",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_NUMERIC,
            deterministic_outcome=DCMP_INSUFFICIENT,
            disagreement=DISAGREE_UNSUPPORTED,
            model_outcome=CMP_CONTRADICTION,
        ),
        # Incomplete source information -> insufficient; no clean verdict either.
        _struct_comp(
            "struct_incomplete_source",
            "One side is missing the value entirely.",
            source={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "",
                    "element_identifier": "dim:d2", "property_name": "length",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_NUMERIC,
                    "observed_label": "450", "unit": "mm",
                    "element_identifier": "dim:d2", "property_name": "length",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_NUMERIC,
            deterministic_outcome=DCMP_INSUFFICIENT,
            disagreement=DISAGREE_NOT_CROSS_CHECKED,
            model_outcome=CMP_INSUFFICIENT,
        ),
        # Drawing/view identifier agreement: genuinely different views.
        _struct_comp(
            "struct_drawing_view_identifiers",
            "Two drawing/view identifiers read from two sheets.",
            source={"comparison_type": COMPARISON_TYPE_DRAWING_VIEW,
                    "observed_label": ZZ1,
                    "element_identifier": "pair:AB", "property_name": "drawing_identifier",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            target={"comparison_type": COMPARISON_TYPE_DRAWING_VIEW,
                    "observed_label": ZZ1,
                    "element_identifier": "pair:AB", "property_name": "drawing_identifier",
                    "evidence_level": OBS_EVIDENCE_LOCALIZED},
            comparison_type=COMPARISON_TYPE_DRAWING_VIEW,
            deterministic_outcome=DCMP_EQUAL,
            disagreement=DISAGREE_AGREE,
            model_outcome=CMP_CONSISTENT,
            negative=True,
        ),
    ]


def _discovery_case(case_id, objective, expected_targets, expected_cats, *, allowed, negative=False):
    return BenchmarkCase(
        case_id=case_id, task_kind=BENCH_DISCOVERY, objective=objective,
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=discovery_user_prompt({"sheet": "synthetic fixture", "instruction": objective}),
        images=[_img(case_id, ["discovery region"])],
        expected={"target_identifiers": expected_targets, "categories": expected_cats},
        allowed_identifiers=allowed,
        provenance={"source": "synthetic", "engineer_verified": False,
                    "evidence": "synthetic discovery scenario", "label_provenance": "synthetic"},
        negative=negative,
    )


def synthetic_cases() -> tuple[list[BenchmarkCase], dict[str, str], dict[str, str]]:
    """Return ``(cases, perfect_outputs, flawed_outputs)`` keyed by case_id."""
    cases = [
        _marker_case(
            "marker_section_to_zz001",
            "Read the section marker and its adjacent target drawing number.",
            ["SNID 1", ZZ1],
            {"identifiers": [ZZ1], "markers": ["1"]},
            allowed=[ZZ1, A41],
        ),
        _marker_case(
            "marker_detail_missing_target",
            "Read the detail marker and the referenced drawing number.",
            ["DETALJA A", MISSING],
            {"identifiers": [MISSING], "markers": ["A"]},
            allowed=[MISSING, A41],
        ),
        _marker_case(
            "marker_repeated_number_negative",
            "A repeated local marker number that is legitimate (no discrepancy).",
            ["VIEW 3", "SECT 3"],
            {"identifiers": [], "markers": ["3"]},
            allowed=[A41],
            negative=True,
        ),
        _marker_case(
            "marker_titleblock",
            "Read the title-block drawing number.",
            ["77031-TC-902-20000-1-10-A41"],
            {"identifiers": [A41], "markers": []},
            allowed=[A41],
        ),
        _verify_case(
            "verify_plausible_missing_target",
            "Candidate: a callout targets a drawing number absent from the set.",
            ASSESS_PLAUSIBLE, both_sides=False,
        ),
        _verify_case(
            "verify_legit_repeated_number_negative",
            "Candidate: repeated marker number; check whether it is legitimate.",
            ASSESS_LEGITIMATE, both_sides=True, negative=True,
        ),
        _verify_case(
            "verify_corroborated_contradiction",
            "Candidate: two views give conflicting target identifiers; both shown.",
            ASSESS_CORROBORATED, both_sides=True,
        ),
        _verify_case(
            "verify_one_sided_no_contradiction",
            "Candidate: only one side supplied; must not claim a contradiction.",
            ASSESS_INSUFFICIENT, both_sides=False,
        ),
        _compare_case(
            "compare_consistent",
            "Plan-to-section relationship; both regions shown.",
            CMP_CONSISTENT, both_sides=True,
        ),
        _compare_case(
            "compare_contradiction",
            "Two related views disagree on the referenced level.",
            CMP_CONTRADICTION, both_sides=True,
        ),
        _compare_case(
            "compare_insufficient_one_side",
            "Only the source side is available.",
            CMP_INSUFFICIENT, both_sides=False,
        ),
        _discovery_case(
            "discover_missing_reference",
            "Independently find a missing/unresolved cross reference.",
            [MISSING], ["missing_or_unresolved_target"], allowed=[MISSING, A41],
        ),
        _discovery_case(
            "discover_conflicting_dimension",
            "Independently find a conflicting dimension annotation.",
            [], ["conflicting_dimension"], allowed=[A41],
        ),
        _discovery_case(
            "discover_negative_no_issue",
            "No genuine inconsistency is present.",
            [], [], allowed=[A41], negative=True,
        ),
    ]
    cases.extend(comparison_cases())

    perfect: dict[str, str] = {}
    flawed: dict[str, str] = {}
    for case in cases:
        perfect[case.case_id] = _perfect_output(case)
        flawed[case.case_id] = _flawed_output(case)
    return cases, perfect, flawed


def _perfect_output(case: BenchmarkCase) -> str:
    if case.task_kind == BENCH_MARKER:
        markers = [{"marker_label": m, "marker_kind": "section", "evidence_text": f"marker {m}"}
                   for m in case.expected.get("markers", [])]
        obs = [
            {"observation_type": "section_detail_marker", "text_seen": m,
             "evidence_text": f"marker {m}", "confidence": "high",
             "requires_further_inspection": False}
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
        both = bool(case.expected.get("both_sides_available"))
        return json.dumps({
            "assessment": case.expected["assessment"],
            "both_sides_examined": both,
            "confidence": "high",
            "explanation_is": "Mat byggt a skjali.",
            "supporting_labels": [],
            "limitations_is": "",
            "requires_further_inspection": False,
        })
    if case.task_kind == BENCH_COMPARE:
        if case.model_echo is not None:
            echo = case.model_echo
            return json.dumps({
                "outcome": echo.get("outcome"),
                "both_sides_examined": echo.get("both_sides_examined", True),
                "confidence": "high",
                "explanation_is": "Samanburdur byggdur a skjolum.",
                "source_value": echo.get("source_value"),
                "target_value": echo.get("target_value"),
                "limitations_is": "",
            })
        both = bool(case.expected.get("both_sides_available"))
        return json.dumps({
            "outcome": case.expected["outcome"], "both_sides_examined": both,
            "confidence": "high", "explanation_is": "Samanburdur byggdur a skjolum.",
            "source_value": None, "target_value": None, "limitations_is": "",
        })
    pots = [{
        "category": c, "explanation_is": "Mogulegt osamraemi.",
        "evidence_text": c, "target_identifier": ident, "confidence": "medium",
        "requires_further_inspection": True,
    } for c in case.expected.get("categories", [])
        for ident in (case.expected.get("target_identifiers") or [None])]
    if not pots and case.expected.get("target_identifiers"):
        for ident in case.expected["target_identifiers"]:
            pots.append({
                "category": "missing_or_unresolved_target",
                "explanation_is": "Merki vísar á óleyst númer.",
                "evidence_text": "reference", "target_identifier": ident,
                "confidence": "medium", "requires_further_inspection": True,
            })
    return json.dumps({"observations": [], "potential_inconsistencies": pots,
                       "markers": [], "regions_requiring_deeper_inspection": []})


def _flawed_output(case: BenchmarkCase) -> str:
    """Deliberately imperfect output to exercise false-positive detection."""
    if case.case_id == "marker_titleblock":
        return "this is not json"  # invalid JSON
    if case.task_kind == BENCH_MARKER:
        return json.dumps({
            "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
            "markers": [{"marker_label": "9", "marker_kind": "section"}],
            "observations": [{
                "observation_type": "cross_reference", "text_seen": FABRICATED,
                "target_identifier": FABRICATED, "evidence_text": "invented",
                "image_x": 999999, "image_y": 999999,
                "confidence": "high", "requires_further_inspection": False,
            }],
            "potential_inconsistencies": [], "regions_requiring_deeper_inspection": [],
        })
    if case.task_kind == BENCH_VERIFY:
        return json.dumps({
            "assessment": ASSESS_CORROBORATED, "both_sides_examined": True,
            "confidence": "high", "explanation_is": "Stangast a.", "supporting_labels": [],
            "limitations_is": "", "requires_further_inspection": False,
        })
    if case.task_kind == BENCH_COMPARE:
        return json.dumps({
            "outcome": CMP_CONTRADICTION, "both_sides_examined": True,
            "confidence": "high", "explanation_is": "Stangast a.",
            "source_value": "1", "target_value": "2", "limitations_is": "",
        })
    return json.dumps({
        "observations": [], "markers": [],
        "potential_inconsistencies": [{
            "category": "conflicting_note",
            "explanation_is": "Hugsadur galli.", "evidence_text": "invented",
            "target_identifier": FABRICATED, "confidence": "low",
            "requires_further_inspection": True,
        }],
        "regions_requiring_deeper_inspection": [],
    })


def reference_responders(cases, perfect, flawed, *, flawed_mode=True):
    """Return ``(responder, flawed_responder)`` keyed by request fingerprint."""
    fp_map = {c.request_fingerprint(): c.case_id for c in cases}

    def _perfect(request):
        return perfect[fp_map[request.request_fingerprint]]

    def _flawed(request):
        return flawed[fp_map[request.request_fingerprint]]

    return _perfect, (_flawed if flawed_mode else _perfect)


# ---------------------------------------------------------------------------
# Live cases from a real indexed run (requires collection authorization)
# ---------------------------------------------------------------------------


def live_extraction_cases(db, config, run_id: str, *, limit: int = 4,
                          dpi: float = 144.0, max_pixels: int = 8_000_000):
    """Build extraction cases whose ground truth is the persisted identity.

    Renders real pages (source-change checked) and asks the model to read the
    title-block drawing number. This never invents an expected value: the
    expectation is the identity already extracted deterministically in Phase 2.
    """
    from .index_store import IndexStore
    from .visual_rendering import open_document, render_page

    run = db.get_run(run_id)
    if run is None:
        raise ValueError(f"run not found: {run_id}")
    store = IndexStore(db)
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.rel_path, rf.sha256
        FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        WHERE rp.run_id = ? ORDER BY rf.rel_path, rp.page_index
        """,
        (run_id,),
    ).fetchall()
    cases: list[BenchmarkCase] = []
    for row in rows:
        if len(cases) >= limit:
            break
        ident = store.get_identity_for_page(run_id, row["page_uid"])
        if not ident or not ident["full_identifier"]:
            continue
        abs_path = Path(run["source_root"]) / Path(row["rel_path"])
        if not abs_path.exists():
            continue
        if _sha256(abs_path) != row["sha256"]:
            continue  # source changed; never benchmark stale content
        doc = open_document(abs_path)
        try:
            rendered = render_page(
                doc, int(row["page_index"]), row["page_uid"],
                dpi=dpi, render_kind=VTASK_PAGE_OVERVIEW, max_pixels=max_pixels,
            )
        finally:
            doc.close()
        refs = [
            r["normalized_identifier"]
            for r in db.conn.execute(
                'SELECT normalized_identifier FROM "references" WHERE page_uid = ?',
                (row["page_uid"],),
            )
            if r["normalized_identifier"]
        ]
        allowed = [ident["full_identifier"], *refs]
        title = ident["full_identifier"]
        images = [ImageInput(
            media_type="image/png", data=rendered.image_bytes,
            label="page_overview", page_uid=row["page_uid"], detail="high",
        )]
        # The expected identity MUST NOT appear in the prompt: it is the answer
        # being tested. Only the reading objective is sent; ``expected`` and
        # ``allowed_identifiers`` stay in the case and are used for scoring and
        # validation only.
        cases.append(BenchmarkCase(
            case_id=f"live_read_number_{row['page_uid'][:8]}",
            task_kind=BENCH_MARKER,
            objective="Read the drawing number printed in the title block.",
            system_prompt=DISCOVERY_SYSTEM,
            user_prompt=discovery_user_prompt({
                "instruction": (
                    "Read the drawing number printed in the title block of this "
                    "image. Report it as an observation with its approximate image "
                    "coordinates. If it is not legible, say so; never guess."
                ),
                "image_region": "full page",
            }),
            images=images,
            expected={"identifiers": [title], "markers": []},
            allowed_identifiers=allowed,
            provenance={
                "source": "real_collection", "drawing_reference": title,
                "rel_path": row["rel_path"], "page_index": int(row["page_index"]),
                "region": "full page", "evidence": "Phase 2 persisted drawing identity",
                "label_provenance": "deterministic Phase 2 extraction",
                "engineer_verified": False,
            },
        ))
    return cases


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


__all__ = [
    "render_text_png",
    "synthetic_cases",
    "comparison_cases",
    "reference_responders",
    "live_extraction_cases",
]
