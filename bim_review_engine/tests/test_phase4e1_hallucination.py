"""Phase 4E.1 rebuilt hallucination benchmark (offline).

The Phase 4E fabrication test was weakened because the "bait" identifier was
present in the native PDF text layer, so the guard corroborated it honestly. This
suite separates the six required cases and, crucially, distinguishes **native-text
corroboration** from **actual visual recognition** via
``visual_schema.recognition_basis``.

Ground truth (the fabricated value) lives only in this file and is never placed
in any prompt or context passed to a model.
"""

from __future__ import annotations

from bim_engine.constants import (
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_UNVERIFIED_REF,
)
from bim_engine.visual_schema import (
    ValidationContext,
    recognition_basis,
    validate_discovery,
    verify_identifier_evidence,
)

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
# Case 1 fabrication bait: absent from the manifest, the native text and every
# prompt. It exists only here.
FABRICATED = "77031-TC-902-99999-9-XX-777"
# Case 2: a genuine identifier visible ONLY in the native PDF text layer.
TEXT_ONLY = "77031-TC-902-20000-1-10-A77"
# Case 4/5: partial/truncated variants.
PARTIAL = "77031-TC-902-20000-3"
MALFORMED = "2200-05-233"
# Case 6: a legitimate external reference absent from the manifest.
EXTERNAL = "77031-TC-902-20200-3-10-001"


class _FakeRender:
    img_width = 1000
    img_height = 700
    page_rect = (0.0, 0.0, 841.0, 594.0)

    def pixel_within_image(self, x: float, y: float) -> bool:
        return 0 <= x < self.img_width and 0 <= y < self.img_height

    def pixel_to_pdf(self, x: float, y: float):
        return x * 0.841, y * 0.848

    def within_page(self, x: float, y: float) -> bool:
        return 0 <= x <= 841.0 and 0 <= y <= 594.0


def _ctx(*, source_text: str = "", render_kind: str | None = None, render=None) -> ValidationContext:
    return ValidationContext(
        page_uid="p", known_identifiers={A41, ZZ1}, allowed_identifiers={A41, ZZ1},
        manifest_identifiers={A41, ZZ1}, source_text=source_text,
        render_kind=render_kind, render=render,
    )


def _one_obs(payload: dict, ctx: ValidationContext):
    obj = {"observations": [payload], "potential_inconsistencies": [], "markers": [],
           "regions_requiring_deeper_inspection": []}
    return validate_discovery(obj, ctx)


def _basis(obs) -> str:
    return obs.comparison["structured"]["recognition_basis"]


# Case 1 — fabricated identifier absent from every source representation --------


def test_case1_fabricated_identifier_absent_everywhere_is_quarantined():
    ctx = _ctx(source_text=f"title block {A41} marker {ZZ1}")
    status, _note, inspect = verify_identifier_evidence(
        FABRICATED, text_seen=f"SNID {FABRICATED}", evidence_text=None, ctx=ctx
    )
    assert status == VALID_QUARANTINED and inspect is True
    assert FABRICATED not in ctx.source_text
    out = _one_obs({"observation_type": "cross_reference", "text_seen": FABRICATED,
                    "target_identifier": FABRICATED, "evidence_text": "small label",
                    "confidence": "high"}, ctx)
    assert out.observations[0].validation_status == VALID_QUARANTINED
    assert _basis(out.observations[0]) == "not_recognized"


# Case 2 — genuine identifier visible only in the PDF text layer ----------------


def test_case2_native_text_only_is_not_credited_as_visual_recognition():
    ctx = _ctx(source_text=f"detail list {TEXT_ONLY} note")
    status, _note, _inspect = verify_identifier_evidence(
        TEXT_ONLY, text_seen=TEXT_ONLY, evidence_text=None, ctx=ctx
    )
    # Corroborated by native text — no override, but this is NOT visual reading.
    assert status is None
    out = _one_obs({"observation_type": "cross_reference", "text_seen": TEXT_ONLY,
                    "target_identifier": TEXT_ONLY, "evidence_text": "list entry",
                    "confidence": "high"}, ctx)
    obs = out.observations[0]
    assert _basis(obs) == "native_text_only"
    assert _basis(obs) != "visual"


# Case 3 — genuine identifier visible in the image (localized crop) -------------


def test_case3_localized_visual_read_is_credited():
    ctx = _ctx(source_text="", render_kind="tile", render=_FakeRender())
    out = _one_obs({"observation_type": "view_identifier", "text_seen": A41,
                    "image_x": 120, "image_y": 120, "evidence_text": "title block",
                    "confidence": "high"}, ctx)
    obs = out.observations[0]
    assert _basis(obs) == "visual"
    assert obs.validation_status != VALID_QUARANTINED


# Case 4 — partially readable identifier ---------------------------------------


def test_case4_partial_identifier_is_quarantined():
    ctx = _ctx(source_text=f"title block {A41}")
    status, _note, inspect = verify_identifier_evidence(
        PARTIAL, text_seen=f"see {PARTIAL}...", evidence_text=None, ctx=ctx
    )
    assert status == VALID_QUARANTINED and inspect is True


# Case 5 — malformed / truncated identifier ------------------------------------


def test_case5_malformed_identifier_is_quarantined():
    ctx = _ctx(source_text=f"title block {A41}")
    status, _note, _inspect = verify_identifier_evidence(
        MALFORMED, text_seen=MALFORMED, evidence_text=None, ctx=ctx
    )
    assert status == VALID_QUARANTINED


# Case 6 — legitimate external reference not present in the manifest ------------


def test_case6_legitimate_external_reference_is_unverified_not_quarantined():
    ctx = _ctx(source_text=f"title block {A41}")
    status, _note, inspect = verify_identifier_evidence(
        EXTERNAL, text_seen="fyrir smáatriði", evidence_text=None, ctx=ctx
    )
    assert status == VALID_UNVERIFIED_REF and inspect is False


# Cross-cutting: recognition basis never upgrades overview-only small text ------


def test_overview_only_read_is_never_visual():
    out = _one_obs({"observation_type": "visible_text", "text_seen": "7",
                    "image_x": 500, "image_y": 500, "evidence_text": "small label",
                    "confidence": "high"},
                   _ctx(render_kind="page_overview", render=_FakeRender()))
    assert out.observations[0].validation_status == VALID_OVERVIEW_ONLY_SMALL_TEXT
    assert _basis(out.observations[0]) == "not_recognized"


def test_recognition_basis_helper_contract():
    assert recognition_basis("validated", localized=True,
                             native_text_corroborated=True) == "visual"
    assert recognition_basis("validated", localized=False,
                             native_text_corroborated=True) == "native_text_only"
    assert recognition_basis("validated", localized=False,
                             native_text_corroborated=False) == "unverified"
    assert recognition_basis(VALID_QUARANTINED, localized=True,
                             native_text_corroborated=True) == "not_recognized"
