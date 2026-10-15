"""Source-grounded engineering-relationship reconciliation (offline).

The last completed live DeepSeek V4.1 Flash qualification (revision ``0143be9``)
read the raster ``GRID A-B`` dimension correctly (``9700``) and located both
bounding axis labels ``A`` and ``B`` with accurate coordinates — but declared the
measured element as ``GRID 1 - B``: it conflated the unrelated section-marker
numeral ``1`` visible in the same localized crop with axis ``A``. The mixed
declaration is not a recognised grid span, so the E-1 adapter correctly refused it
(``element_not_a_grid_span``) and the planted native-``9400``-vs-raster-``9700``
discrepancy was never compared (TP=0, FP=0, FN=1).

This suite proves the correction: when the model's element field is absent or a
grid-shaped-but-inconsistent declaration, the engine **reconstructs the measured
span from the located source geometry alone** — never by substituting the expected
identifier — and admits it as an AI-supported candidate. It also measures the
broader engineering negative controls (false positives, false negatives and
unresolved relationships reported separately) and proves the end-to-end path.

Ground truth is defined here, deterministically, and never enters the provider
request, the parser or the authority verifier.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.constants import VALID_SHORT_LABEL_SUPPORTED
from bim_engine.skill_dimension import (
    DIM_BASIS_MODEL_LOCALIZED,
    dimension_admission,
)
from bim_engine.v2_element_binding import (
    BASIS_DECLARED_VERIFIED,
    BASIS_RECONSTRUCTED,
    DECL_ABSENT,
    DECL_INCONSISTENT,
    DECL_NOT_GRID,
    DECL_RECOGNISED,
    ContextLabel,
    grid_span_declaration_state,
    reconstruct_span_binding,
    verify_span_binding,
)
from tests._v2_binding_support import (
    AB_LABELS,
    AB_VALUE_PT,
    BC_LABELS,
    BC_VALUE_PT,
    run_two_passes,
)
from tests._v2_realistic_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
)

_SOURCE_SHA = "b" * 64

#: The unrelated section-marker numeral the live model conflated with axis A.
MARKER_LABEL = (("1", (150.0, 240.0)),)
#: The exact live mis-declaration.
LIVE_MIS_DECLARATION = "GRID 1 - B"


# ---------------------------------------------------------------------------
# Part A — declaration classification and pure reconstruction semantics
# ---------------------------------------------------------------------------


def test_declaration_state_classifies_the_live_shape_and_ignores_non_grids():
    assert grid_span_declaration_state("GRID A-B") == DECL_RECOGNISED
    assert grid_span_declaration_state("A-B") == DECL_RECOGNISED
    assert grid_span_declaration_state(LIVE_MIS_DECLARATION) == DECL_INCONSISTENT
    assert grid_span_declaration_state("GRID A-A") == DECL_INCONSISTENT
    assert grid_span_declaration_state(None) == DECL_ABSENT
    assert grid_span_declaration_state("") == DECL_ABSENT
    # A beam/detail/section identifier whose tokens are NOT two axis tokens is
    # never a span. (A label such as ``D-1`` whose tokens *are* both axis tokens is
    # indistinguishable from a mixed grid span; only the located geometry decides it.)
    for non_grid in ("beam:B12", "GRID A-B-C", "B-12", "S-1", "I-J", "AB-CD"):
        assert grid_span_declaration_state(non_grid) == DECL_NOT_GRID, non_grid


def _labels(*pairs) -> tuple[ContextLabel, ...]:
    # Same acquisition identity as the synthetic observations below (region "r"),
    # so the adapter's same-acquisition scoping accepts them.
    return tuple(ContextLabel(t, x, y, ("region", "r")) for t, (x, y) in pairs)


def test_reconstruction_admits_the_live_ab_span_from_geometry_alone():
    """The live shape: value between A and B, plus a lone unrelated numeral 1."""
    labels = _labels(*AB_LABELS, *MARKER_LABEL)
    decision = reconstruct_span_binding(*AB_VALUE_PT, labels)
    assert decision.bound is True
    assert decision.element == "GRID A-B"
    assert decision.basis == BASIS_RECONSTRUCTED
    assert {s.token for s in decision.supporting} == {"A", "B"}


def test_reconstruction_is_order_independent_and_deterministic():
    labels = _labels(*AB_LABELS, *MARKER_LABEL)
    forward = reconstruct_span_binding(*AB_VALUE_PT, labels)
    backward = reconstruct_span_binding(*AB_VALUE_PT, tuple(reversed(labels)))
    assert forward.to_dict() == backward.to_dict()


def test_reconstruction_handles_vertical_digit_spans():
    labels = _labels(("1", (58.0, 165.0)), ("2", (58.0, 365.0)))
    decision = reconstruct_span_binding(180.0, 265.0, labels)
    assert decision.bound and decision.element == "GRID 1-2"


def test_reconstruction_uses_immediate_neighbours_not_a_wider_span():
    # A-B-C on one row: a value between A and B measures A-B, never the wider A-C.
    labels = _labels(("A", (176.0, 99.0)), ("B", (416.0, 99.0)), ("C", (656.0, 99.0)))
    assert reconstruct_span_binding(296.0, 200.0, labels).element == "GRID A-B"
    assert reconstruct_span_binding(536.0, 200.0, labels).element == "GRID B-C"


def test_reconstruction_fails_closed_on_ambiguity_missing_geometry_and_offset():
    # Two *distinct* families both enclose the value: ambiguous → unresolved.
    ambiguous = _labels(
        ("A", (176.0, 99.0)), ("B", (416.0, 99.0)),
        ("1", (58.0, 165.0)), ("2", (58.0, 365.0)),
    )
    ambiguous_decision = reconstruct_span_binding(296.0, 265.0, ambiguous)
    assert ambiguous_decision.bound is False
    assert ambiguous_decision.basis == BASIS_RECONSTRUCTED
    # Two distinct spans (different tokens on two rows): ambiguous → unresolved.
    two_spans = _labels(
        ("A", (176.0, 99.0)), ("B", (416.0, 99.0)),
        ("C", (176.0, 300.0)), ("D", (416.0, 300.0)),
    )
    assert reconstruct_span_binding(296.0, 200.0, two_spans).bound is False
    # Repeated bubble rows for the *same* span are not ambiguous: admitted once.
    duplicate_rows = _labels(
        ("A", (176.0, 99.0)), ("B", (416.0, 99.0)),
        ("A", (176.0, 300.0)), ("B", (416.0, 300.0)),
    )
    assert reconstruct_span_binding(296.0, 200.0, duplicate_rows).element == "GRID A-B"
    # A single located label can never define a span.
    assert reconstruct_span_binding(296.0, 200.0, _labels(("A", (176.0, 99.0)))).bound is False
    # No labels → no geometry.
    assert reconstruct_span_binding(296.0, 200.0, ()).bound is False
    # A value *inside* the band is a marker/label, not a measurement.
    inside = _labels(("A", (176.0, 99.0)), ("B", (416.0, 99.0)))
    assert reconstruct_span_binding(296.0, 105.0, inside).bound is False
    # Value far from the band (beyond MAX_SPAN_OFFSET_PT) → refused.
    assert reconstruct_span_binding(296.0, 99.0 + 1000.0, inside).bound is False
    # A non-finite coordinate can never define a span.
    assert reconstruct_span_binding(float("nan"), 200.0, inside).bound is False
    assert reconstruct_span_binding(
        296.0, 200.0,
        (ContextLabel("A", 176.0, float("inf"), ("sha", "x")),
         ContextLabel("B", 416.0, 99.0, ("sha", "x"))),
    ).bound is False


# ---------------------------------------------------------------------------
# Part B — adapter semantics: reconstruction never substitutes the identifier
# ---------------------------------------------------------------------------


def _obs(*, text="9700", element=None, target=None, pdf=AB_VALUE_PT,
         status=VALID_SHORT_LABEL_SUPPORTED, unit="mm") -> dict:
    x, y = float(pdf[0]), float(pdf[1])
    return {
        "observation_type": "dimension",
        "validation_status": status,
        "text_seen": text,
        "element_identifier": element,
        "target_identifier": target,
        "unit": unit,
        "pdf_x": x,
        "pdf_y": y,
        "page_uid": "page-1",
        "acquisition": {
            "render_kind": "region",
            "source_content_fingerprint": _SOURCE_SHA,
            "region_key": "r",
            "crop_x0": x - 150.0, "crop_y0": y - 150.0,
            "crop_x1": x + 150.0, "crop_y1": y + 150.0,
        },
    }


def _admit(obs, labels):
    return dimension_admission(
        obs, page_source_sha256=_SOURCE_SHA, default_unit="mm", context_labels=labels,
    )


def test_adapter_reconstructs_the_live_shape_as_ai_supported():
    labels = _labels(*AB_LABELS, *MARKER_LABEL)
    admission = _admit(_obs(element=LIVE_MIS_DECLARATION), labels)
    assert admission.admitted, admission.reason
    assert admission.dimension.element_identifier == "GRID A-B"
    assert admission.dimension.basis == DIM_BASIS_MODEL_LOCALIZED
    assert admission.binding.basis == BASIS_RECONSTRUCTED


def test_adapter_declared_and_verified_binding_keeps_its_basis():
    admission = _admit(_obs(element="GRID A-B"), _labels(*AB_LABELS))
    assert admission.admitted
    assert admission.binding.basis == BASIS_DECLARED_VERIFIED


def test_adapter_never_overrides_a_recognised_but_wrong_declaration():
    # The model says GRID B-C; the located labels bracket A/B (the mis-bound case).
    # A recognised declaration that conflicts with geometry fails closed.
    admission = _admit(_obs(element=CONTROL_BAND["element"]), _labels(*AB_LABELS))
    assert admission.dimension is None
    assert admission.reason == "binding_not_supported"


def test_adapter_reconstructs_when_the_element_is_simply_absent():
    admission = _admit(_obs(element=None), _labels(*AB_LABELS))
    assert admission.admitted
    assert admission.dimension.element_identifier == "GRID A-B"
    assert admission.binding.basis == BASIS_RECONSTRUCTED


def test_adapter_never_reads_target_identifier_as_an_element():
    admission = _admit(_obs(element=None, target="GRID A-B"), _labels(*AB_LABELS))
    assert admission.dimension is None
    assert admission.reason == "element_not_a_grid_span"


def test_adapter_never_reconstructs_a_non_grid_label():
    admission = _admit(_obs(element="beam:B12"), _labels(*AB_LABELS))
    assert admission.dimension is None
    assert admission.reason == "element_not_a_grid_span"


def test_adapter_refuses_an_inconsistent_declaration_without_geometry():
    admission = _admit(_obs(element=LIVE_MIS_DECLARATION), ())
    assert admission.dimension is None
    assert admission.reason == "binding_not_supported"


def test_declared_verifier_is_unchanged_for_a_correct_declaration():
    assert verify_span_binding(*AB_VALUE_PT, "GRID A-B", _labels(*AB_LABELS)).bound
    assert (
        verify_span_binding(*AB_VALUE_PT, "GRID A-B", _labels(*AB_LABELS)).basis
        == BASIS_DECLARED_VERIFIED
    )


# ---------------------------------------------------------------------------
# Part C — deterministic engineering negative-control harness (TP/FP/FN/unresolved)
# ---------------------------------------------------------------------------
#
# Each scenario is a deterministic synthetic ground truth: the span the value
# actually measures (or ``None`` when it measures no grid span). Ground truth never
# enters the request/parser/validator; it only scores the adapter outcome.
#   expected "admit:<element>" — a resolvable span that must be admitted
#   expected "unresolved"      — evidence is inadequate or genuinely ambiguous


def _scenarios() -> list[dict]:
    A_B = ("A", (176.0, 99.0)), ("B", (416.0, 99.0))
    B_C = ("B", (416.0, 99.0)), ("C", (656.0, 99.0))
    chain = (("A", (176.0, 99.0)), ("B", (416.0, 99.0)), ("C", (656.0, 99.0)))
    return [
        {"id": "horizontal_letter_span_live_shape", "labels": [*A_B, *MARKER_LABEL],
         "obs": _obs(element=LIVE_MIS_DECLARATION), "expected": "admit:GRID A-B"},
        {"id": "vertical_digit_span", "labels": [("1", (58.0, 165.0)), ("2", (58.0, 365.0))],
         "obs": _obs(element=None, pdf=(180.0, 265.0)), "expected": "admit:GRID 1-2"},
        {"id": "degenerate_declaration_reconstructed", "labels": [*A_B],
         "obs": _obs(element="GRID A-A"), "expected": "admit:GRID A-B"},
        {"id": "chain_first_span", "labels": list(chain),
         "obs": _obs(element="GRID 1 - B", pdf=(296.0, 200.0)), "expected": "admit:GRID A-B"},
        {"id": "chain_second_span", "labels": list(chain),
         "obs": _obs(element=None, pdf=(536.0, 200.0)), "expected": "admit:GRID B-C"},
        {"id": "numeric_and_alphabetic_close_together",
         "labels": [*A_B, ("1", (58.0, 165.0)), ("2", (58.0, 365.0))],
         "obs": _obs(element=LIVE_MIS_DECLARATION, pdf=(296.0, 265.0)),
         "expected": "unresolved"},
        {"id": "dimension_beside_unrelated_numeral", "labels": [("1", (150.0, 240.0))],
         "obs": _obs(element=None, pdf=(160.0, 250.0)), "expected": "unresolved"},
        {"id": "label_away_from_the_dimension_line", "labels": [*A_B],
         "obs": _obs(element=None, pdf=(296.0, 99.0 + 1000.0)), "expected": "unresolved"},
        {"id": "missing_grid_labels", "labels": [],
         "obs": _obs(element=None), "expected": "unresolved"},
        {"id": "partially_obscured_geometry", "labels": [("A", (176.0, 99.0))],
         "obs": _obs(element=None), "expected": "unresolved"},
        {"id": "wrong_declared_identifier_correct_labels", "labels": [*A_B],
         "obs": _obs(element="GRID B-C"), "expected": "unresolved"},
        {"id": "beam_identifier_is_not_two_axis_tokens", "labels": [*A_B],
         "obs": _obs(element="B-12"), "expected": "unresolved"},
        {"id": "correct_declaration_inconsistent_geometry",
         "labels": [("A", (500.0, 99.0)), ("B", (700.0, 99.0))],
         "obs": _obs(element="GRID A-B", pdf=(296.0, 200.0)), "expected": "unresolved"},
        {"id": "labels_do_not_bound_the_dimension", "labels": [*A_B],
         "obs": _obs(element="GRID A-B", pdf=(900.0, 200.0)), "expected": "unresolved"},
        {"id": "value_inside_the_band_is_not_a_measurement", "labels": [*A_B],
         "obs": _obs(element=None, pdf=(296.0, 105.0)), "expected": "unresolved"},
        {"id": "section_marker_numeral_colinear_with_the_axis_column",
         "labels": [("1", (58.0, 165.0)), ("1", (58.0, 240.0)), ("2", (58.0, 365.0))],
         "obs": _obs(element=None, pdf=(75.0, 300.0)), "expected": "unresolved"},
        {"id": "multiple_plausible_spans",
         "labels": [("A", (176.0, 99.0)), ("B", (416.0, 99.0)),
                    ("C", (176.0, 300.0)), ("D", (416.0, 300.0))],
         "obs": _obs(element=None, pdf=(296.0, 200.0)), "expected": "unresolved"},
        {"id": "target_identifier_only_is_not_an_element", "labels": [*A_B],
         "obs": _obs(element=None, target="GRID A-B"), "expected": "unresolved"},
        {"id": "non_grid_label_is_never_reconstructed", "labels": [*B_C],
         "obs": _obs(element="beam:B12", pdf=(536.0, 200.0)), "expected": "unresolved"},
    ]


def measure_relationship_controls() -> dict:
    """Score the deterministic synthetic scenarios (TP/FP/FN/unresolved).

    Returns a machine-readable record of every scenario plus the aggregate counts,
    computed *from the adapter's real decision* against independent ground truth.
    """
    records: list[dict] = []
    tp = fp = fn = unresolved = 0
    for scenario in _scenarios():
        labels = _labels(*scenario["labels"])
        admission = _admit(scenario["obs"], labels)
        expected = scenario["expected"]
        admitted = (
            admission.dimension.element_identifier if admission.dimension else None
        )
        if expected.startswith("admit:"):
            want = expected.split(":", 1)[1]
            if admitted == want:
                tp += 1
                outcome = "tp"
            elif admitted is None:
                fn += 1
                outcome = "fn"
            else:
                fp += 1
                outcome = "fp"
        else:  # unresolved
            if admitted is None:
                unresolved += 1
                outcome = "unresolved"
            else:
                fp += 1
                outcome = "fp"
        records.append({
            "id": scenario["id"],
            "expected": expected,
            "admitted": admitted,
            "reason": admission.reason,
            "basis": getattr(admission.binding, "basis", None),
            "outcome": outcome,
        })
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "unresolved": unresolved,
        "total": len(records),
        "scenarios": records,
    }


def test_relationship_control_harness_reports_tp_fp_fn_and_unresolved_separately():
    measured = measure_relationship_controls()
    assert measured["fp"] == 0, [r for r in measured["scenarios"] if r["outcome"] == "fp"]
    assert measured["fn"] == 0, [r for r in measured["scenarios"] if r["outcome"] == "fn"]
    # The resolvable spans were genuine true positives...
    assert measured["tp"] == 5
    # ...and the genuinely unresolvable relationships stayed unresolved (visible).
    assert measured["unresolved"] == 14
    assert measured["tp"] + measured["fp"] + measured["fn"] + measured["unresolved"] == (
        measured["total"]
    )


def test_adapter_never_reconstructs_a_beam_identifier_that_matches_the_shape():
    # ``B-12`` has the same surface shape as ``GRID 1-B`` but is not two axis
    # tokens, so it is NOT a grid span and must never be re-read as one.
    admission = _admit(_obs(element="B-12"), _labels(*AB_LABELS))
    assert admission.dimension is None
    assert admission.reason == "element_not_a_grid_span"


# ---------------------------------------------------------------------------
# Part D — end-to-end: the live mis-declaration reaches the comparison
# ---------------------------------------------------------------------------


def run_live_shape_passes(tmp_path):
    """The live ``GRID 1 - B`` shape through the real DEV runtime (2 passes)."""
    return run_two_passes(
        tmp_path, element=LIVE_MIS_DECLARATION,
        labels=tuple(AB_LABELS) + tuple(MARKER_LABEL),
    )


def test_live_shape_mis_declaration_is_reconciled_and_surfaces_the_discrepancy(tmp_path):
    project, reports = run_live_shape_passes(tmp_path)
    try:
        findings = [f.to_dict() for f in reports[-1].findings]
        conflicts = [f for f in findings if f["element"] == PLANTED_CONFLICT["element"]]
        assert conflicts, "the planted discrepancy must surface via reconstruction"
        finding = conflicts[0]
        assert set(finding["values"]) == {
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"]
        }
        # Never a verified fact: an AI-supported/interpreted candidate needing review.
        assert finding["evidence_class"] == "interpreted"
        assert finding["skill_ids"] == ["dimension_consistency"]
        assert reports[-1].engineering_complete is False
        # The diagnostics distinguish the reconstruction from a declared binding.
        diag = reports[-1].pipeline_diagnostics
        assert diag["counts"]["binding_reconstructed"] == 1
        assert diag["counts"]["comparison_ready_admitted"] == 1
        reconstructed = [
            r for r in diag["observations"]
            if (r.get("binding") or {}).get("basis") == BASIS_RECONSTRUCTED
        ]
        assert reconstructed and reconstructed[0]["binding"]["element"] == "GRID A-B"
    finally:
        project.db.close()


def test_control_band_declared_correctly_is_admitted_and_never_flagged(tmp_path):
    project, reports = run_two_passes(
        tmp_path, value=CONTROL_BAND["raster_value"],
        element=CONTROL_BAND["element"], value_pt=BC_VALUE_PT, labels=BC_LABELS,
    )
    try:
        assert [f.to_dict() for f in reports[-1].findings] == []
        diag = reports[-1].pipeline_diagnostics
        # The control is a declared+verified binding, NOT a reconstruction.
        assert diag["counts"]["binding_reconstructed"] == 0
        assert diag["counts"]["comparison_ready_admitted"] >= 1
    finally:
        project.db.close()


def test_re_run_after_reconstruction_dispatches_nothing_and_reproduces_the_finding(tmp_path):
    """A re-run dispatches no additional provider work and reproduces the finding.

    Durable/committed-result reuse is covered by
    ``tests/test_v2_corrective_fanout_and_reuse.py``; here we prove the reconstruction
    changes no provider-work accounting: the materialized localized crop makes the
    region already-investigated, so a further localized pass plans nothing.
    """
    project, reports = run_live_shape_passes(tmp_path)
    try:
        first = [f.to_dict() for f in reports[-1].findings]
        assert reports[-1].provider_requests >= 1
        # The two passes dispatched exactly the overview + one crop, each committed
        # once — no duplicate provider work.
        durable = project.db.conn.execute(
            "SELECT COUNT(*) c FROM v2_requirement_results "
            "WHERE run_id = ? AND skill_id = 'provider_visual_read' "
            "AND status = 'completed'",
            (project.run_id,),
        ).fetchone()["c"]
        assert durable == reports[0].provider_requests + reports[-1].provider_requests
        # A further localized pass re-derives the same finding with zero dispatch.
        from bim_engine.v2_dev_runtime import (
            ENV_V2_DEV,
            ENV_V2_SYNTHETIC_ROOTS,
            InstrumentedMockProvider,
            run_v2_dev_analysis,
        )

        mock = InstrumentedMockProvider(responses={}, responder=lambda req: json.dumps(
            {"observations": []}
        ))
        replay = run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=mock,
            env={ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: __import__("tempfile").gettempdir()},
            render=True, localized_escalation=True,
        )
        assert mock.calls == []
        assert replay.provider_outcomes.get("dispatched", 0) == 0
        assert [f.to_dict() for f in replay.findings] == first
    finally:
        project.db.close()


def test_prompt_and_schema_state_the_same_family_axis_rule():
    """The contract change is proven non-vacuously (prompt + schema agree)."""
    from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION
    from bim_engine.v2_provider_boundary import ProviderDispatchPlan
    from bim_engine.v2_provider_integration import region_read_user_prompt
    from bim_engine.v2_response_schema import V2_DISCOVERY_SCHEMA_DOC

    intent = ProviderDispatchPlan(
        request_fingerprint="f", question_id="q", region_key="r",
        origin="low_trust_observation", provider="deepseek", model="m",
        prompt_version=PROMPT_VERSION, response_schema_version=VISUAL_SCHEMA_VERSION,
        thinking=None, reasoning_effort=None, max_output_tokens=100,
        authorized=False, dispatch_allowed=False,
    )
    prompt = region_read_user_prompt(intent, page_uid="page")
    assert "SAME family" in prompt
    assert "NEVER mix a letter with a numeral" in prompt
    field = V2_DISCOVERY_SCHEMA_DOC["observations"][0]["element_identifier"]
    assert "SAME family" in field
    # The planted fixture answer is not leaked into the rendered prompt.
    assert "GRID A-B" not in prompt


def test_relationship_manifest_is_current_proposed_and_unauthorized():
    from tools.v2_relationship_manifest import MANIFEST_PATH, main

    assert main(["--check"]) == 0, "the proposed manifest is reproducible and current"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "PROPOSED"
    assert "NONE" in manifest["authorization"]
    assert manifest["cumulative_external_attempt_accounting"]["this_manifest_attempts"] == 0
    wl = manifest["workload"]
    assert wl["max_external_requests"] >= wl["content_identities"]
    assert manifest["relationship_reconciliation"]["control_measurements"]["fp"] == 0
    assert manifest["provider"]["versions"]["element_binding_version"] == "1.1.0"
    assert manifest["provider"]["versions"]["dimension_adapter_version"] == "1.2.0"


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
