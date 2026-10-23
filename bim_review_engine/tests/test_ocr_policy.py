"""Stage 1 OCR policy tests: selective triggering, rotation, ambiguity."""

from __future__ import annotations

from bim_engine.ocr_policy import (
    OcrMode,
    OcrPolicyThresholds,
    PageContentClass,
    PageSignals,
    RegionRole,
    RegionSignals,
    UncertaintyClass,
    ambiguity_classes,
    ambiguity_variants,
    assess_page,
    native_sufficiency,
    plan_ocr,
    plan_tiles,
    region_need,
    regions_for_roles,
    summarize_plan,
)


def _title(region_id="title", **kwargs):
    values = dict(
        region_id=region_id,
        role=RegionRole.TITLE_BLOCK,
        bbox=(900.0, 50.0, 1150.0, 350.0),
    )
    values.update(kwargs)
    return RegionSignals(**values)


def test_body_text_does_not_hide_an_unread_title_block():
    page = PageSignals(
        page_uid="p1",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=4200,
        native_span_count=300,
        text_block_count=40,
        image_block_count=0,
        image_coverage_ratio=0.0,
        regions=(_title(native_char_count=0, native_span_count=0),),
    )

    assessment = assess_page(page)
    assert assessment.native_sufficient is False
    assert assessment.ocr_required is True
    assert RegionRole.TITLE_BLOCK in assessment.required_roles
    assert any("title" in reason for reason in assessment.reasons)

    plan = plan_ocr(page)
    assert plan.mode is OcrMode.REGION
    assert plan.required is True
    assert [region.role for region in plan.regions] == [RegionRole.TITLE_BLOCK]
    assert plan.regions[0].bbox == (900.0, 50.0, 1150.0, 350.0)


def test_native_char_count_alone_is_not_complete_evidence():
    page = PageSignals(
        page_uid="p2",
        native_char_count=500,
        native_span_count=0,
        text_block_count=0,
        image_block_count=0,
    )
    sufficient, reasons, uncertainties, _ = native_sufficiency(page)
    assert sufficient is False
    assert reasons
    assert UncertaintyClass.NATIVE_ABSENT in uncertainties


def test_native_text_with_complete_regions_needs_no_ocr():
    page = PageSignals(
        page_uid="p3",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=4200,
        native_span_count=300,
        text_block_count=40,
        image_block_count=1,
        image_coverage_ratio=0.1,
        regions=(
            _title(
                native_char_count=120,
                native_span_count=18,
                image_coverage_ratio=0.05,
            ),
        ),
    )
    assessment = assess_page(page)
    assert assessment.native_sufficient is True
    assert assessment.ocr_required is False
    assert plan_ocr(page).mode is OcrMode.NONE


def test_raster_only_page_requires_fallback_and_is_not_native_sufficient():
    page = PageSignals(
        page_uid="p4",
        page_width_pt=2384.0,
        page_height_pt=1684.0,
        native_char_count=0,
        native_span_count=0,
        text_block_count=0,
        image_block_count=1,
        image_coverage_ratio=1.0,
    )
    assessment = assess_page(page)
    assert assessment.content_class is PageContentClass.RASTER_ONLY
    assert assessment.native_sufficient is False
    assert UncertaintyClass.RASTER_ONLY in assessment.uncertainties

    plan = plan_ocr(page)
    assert plan.required is True
    assert plan.mode in (OcrMode.FULL_PAGE, OcrMode.TILED)


def test_large_raster_page_uses_bounded_tiles():
    page = PageSignals(
        page_uid="p5",
        page_width_pt=2384.0,
        page_height_pt=1684.0,
        native_char_count=0,
        native_span_count=0,
        image_block_count=1,
        image_coverage_ratio=1.0,
    )
    plan = plan_ocr(page)
    assert plan.mode is OcrMode.TILED
    assert len(plan.tiles) > 1
    for tile in plan.tiles:
        x0, y0, x1, y1 = tile.bbox
        assert 0.0 <= x0 < x1 <= 2384.0
        assert 0.0 <= y0 < y1 <= 1684.0


def test_mixed_page_is_region_first_not_full_page():
    page = PageSignals(
        page_uid="p6",
        page_width_pt=2384.0,
        page_height_pt=1684.0,
        native_char_count=800,
        native_span_count=60,
        text_block_count=12,
        image_block_count=2,
        image_coverage_ratio=0.45,
        regions=(
            _title(
                native_char_count=0,
                native_span_count=0,
                image_coverage_ratio=0.8,
            ),
        ),
    )
    assessment = assess_page(page)
    assert assessment.content_class in (
        PageContentClass.MIXED,
        PageContentClass.RASTER_DOMINANT,
    )
    plan = plan_ocr(page)
    assert plan.mode is OcrMode.REGION
    assert all(region.role is RegionRole.TITLE_BLOCK for region in plan.regions)


def test_rotated_native_direction_proposes_quadrant_rotations():
    need = region_need(
        _title(
            native_char_count=40,
            native_span_count=4,
            native_direction=(0.0, -1.0),
        )
    )
    assert need.required is True
    assert need.rotation_candidates == (90, 270)
    assert UncertaintyClass.ROTATED_TEXT in need.uncertainties


def test_low_contrast_region_selects_adaptive_preprocessing():
    need = region_need(
        _title(
            native_char_count=0,
            native_span_count=0,
            low_contrast=True,
            image_coverage_ratio=0.6,
        )
    )
    assert need.preferred_preprocessing == "adaptive_contrast"
    assert need.preferred_dpi == OcrPolicyThresholds().fallback_dpi
    assert UncertaintyClass.LOW_CONTRAST in need.uncertainties


def test_ambiguity_classes_cover_engineering_confusions():
    text = "PRJ-2O26-STR-DWG-1O42 REV 5"
    classes = ambiguity_classes(text)
    codes = {entry.code for entry in classes}
    assert "zero_oh" in codes
    assert "one_eye_ell" in codes
    assert "five_ess" in codes
    zero = next(entry for entry in classes if entry.code == "zero_oh")
    assert zero.positions
    assert zero.alternatives == ("0", "O", "o")


def test_ambiguity_variants_are_bounded_and_preserve_the_original():
    text = "A-1O1"
    variants = ambiguity_variants(text, max_variants=64)
    assert variants[0] == text
    assert len(variants) <= 64
    assert len(set(variants)) == len(variants)
    assert "A-101" in variants


def test_plan_tiles_are_deterministic_and_cover_the_region():
    first = plan_tiles((0.0, 0.0, 2384.0, 1684.0), dpi=200, max_side_px=2000)
    second = plan_tiles((0.0, 0.0, 2384.0, 1684.0), dpi=200, max_side_px=2000)
    assert first == second
    assert first
    assert first[0].bbox[0] == 0.0
    assert first[0].bbox[1] == 0.0
    assert max(tile.bbox[2] for tile in first) == 2384.0
    assert max(tile.bbox[3] for tile in first) == 1684.0


def test_scan_metadata_forces_ocr_even_with_text_layer():
    page = PageSignals(
        page_uid="p7",
        native_char_count=5000,
        native_span_count=400,
        text_block_count=50,
        scan_metadata=True,
    )
    assessment = assess_page(page)
    assert assessment.native_sufficient is False
    assert UncertaintyClass.SCAN_METADATA in assessment.uncertainties


def test_role_filtering_preserves_order():
    page = PageSignals(
        page_uid="p8",
        page_width_pt=1000.0,
        page_height_pt=800.0,
        native_char_count=0,
        native_span_count=0,
        image_block_count=1,
        image_coverage_ratio=1.0,
        regions=(
            _title("title", native_span_count=0),
            RegionSignals(
                region_id="notes",
                role=RegionRole.NOTES,
                bbox=(0.0, 0.0, 100.0, 100.0),
                native_span_count=0,
            ),
        ),
    )
    needs = assess_page(page).region_needs
    filtered = regions_for_roles(needs, (RegionRole.NOTES,))
    assert [need.region_id for need in filtered] == ["notes"]


def test_plan_serialization_is_machine_readable():
    page = PageSignals(
        page_uid="p9",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=0,
        native_span_count=0,
        image_block_count=1,
        image_coverage_ratio=1.0,
        regions=(_title(native_span_count=0),),
    )
    summary = summarize_plan(plan_ocr(page))
    assert summary["mode"] == "region"
    assert summary["required"] is True
    assert summary["regions"] == 1
    assert summary["policy_version"]


def test_truly_empty_page_does_not_trigger_ocr():
    page = PageSignals(
        page_uid="empty",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=0,
        native_span_count=0,
        text_block_count=0,
        image_block_count=0,
        image_coverage_ratio=0.0,
        vector_path_count=0,
    )
    assessment = assess_page(page)
    assert assessment.content_class is PageContentClass.EMPTY
    assert assessment.ocr_required is False
    assert assessment.native_sufficient is False
    assert plan_ocr(page).mode is OcrMode.NONE


def test_complete_native_ambiguous_titleblock_does_not_trigger_ocr():
    """A well-read native title block is authoritative even with 0/O or 1/I.

    Ambiguity is preserved as a hypothesis by the identity layer; it is not a
    reason to OCR a whole sheet that was already read natively.
    """

    page = PageSignals(
        page_uid="p-native-ambiguous",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=120,
        native_span_count=12,
        text_block_count=2,
        regions=(
            _title(
                native_char_count=60,
                native_span_count=6,
                text_ambiguity=("one_eye_ell", "zero_oh"),
            ),
        ),
    )
    plan = plan_ocr(page)
    assert plan.mode is OcrMode.NONE
    assert plan.required is False


def test_sparse_ambiguous_native_identifier_requests_targeted_verification():
    page = PageSignals(
        page_uid="p-native-sparse",
        page_width_pt=1191.0,
        page_height_pt=842.0,
        native_char_count=5,
        native_span_count=1,
        regions=(
            _title(
                native_char_count=5,
                native_span_count=1,
                text_ambiguity=("one_eye_ell", "zero_oh"),
            ),
        ),
    )
    plan = plan_ocr(page)
    assert plan.mode is OcrMode.REGION
    assert plan.required is True
    assert any("confusable" in reason for reason in plan.reasons)
