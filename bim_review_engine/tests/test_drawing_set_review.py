"""Phase 22 proofs for the drawing-set reference coverage review.

These are synthetic, deterministic tests of the read-time review model. They do
not claim real-corpus accuracy and they do not use client drawings.
"""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.drawing_set_review import (
    CATEGORY_AMBIGUOUS_TARGET,
    CATEGORY_IDENTIFIER_VARIANT,
    CATEGORY_INCOMPLETE_IDENTIFIER,
    CATEGORY_NOT_SUPPLIED,
    CATEGORY_OUTSIDE_PROJECT,
    CATEGORY_AMBIGUOUS_VIEW,
    CATEGORY_REVISION_UNRESOLVED,
    CATEGORY_SOURCE_VIEW_NOT_GROUNDED,
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
    CATEGORY_TARGET_VIEW_NOT_LOCATED,
    DRAWING_SET_REVIEW_VERSION,
    build_drawing_set_review,
)
from bim_engine.profiles import TEKLA_IS, find_identifiers


def _identity(page_uid, identifier, *, revision="T01", discipline="90200"):
    return {
        "page_uid": page_uid,
        "full_identifier": identifier,
        "normalized_identifier": identifier,
        "revision_issue": revision,
        "discipline": discipline,
        "drawing_type": "Burðarvirki",
        "drawing_category": "Snið og deili",
    }


def _view(page_uid, key, heading):
    return SimpleNamespace(
        page_uid=page_uid,
        view_key=key,
        heading=heading,
        scope_kind="detail",
        scale_status="explicit",
        applicable_scales=(20,),
    )


def _link(
    reference_id,
    source_page,
    *,
    raw,
    target_page=None,
    target_identifier=None,
    reference_type="callout_target",
    page_status="resolved_unique",
    relationship_status="admitted",
    relationship_basis="printed_callout_and_unique_target_view_label",
    refusal_reason=None,
    source_view=True,
    target_view=True,
    target_view_status="resolved_unique",
    target_view_candidates=(),
    target_candidates=(),
    marker="1",
    source_revision="T01",
    target_revision="T01",
    revision_relationship="unknown",
    context_text=None,
):
    source_heading = "Grunnmynd B41" if source_view else None
    target_heading = "1 SNIÐ" if target_view else None
    return SimpleNamespace(
        reference_id=reference_id,
        reference_type=reference_type,
        raw_identifier=raw,
        normalized_identifier=raw,
        printed_marker_label=marker,
        marker_kind="section",
        source_page_uid=source_page,
        source_drawing_identifier="21031-TC-902-20000-1-00-B41",
        source_revision=source_revision,
        target_page_uid=target_page,
        target_drawing_identifier=target_identifier,
        target_revision=target_revision if target_page else None,
        page_resolution_status=page_status,
        target_candidates=target_candidates,
        source_view=SimpleNamespace(
            page_uid=source_page,
            view_key=f"{source_page}-view",
            heading=source_heading,
            scope_kind="plan",
            scale_status="explicit",
            applicable_scales=(50,),
            namespaced_key=f"{source_page}/view",
        )
        if source_view
        else None,
        source_view_basis="page_scope",
        target_view_resolution=SimpleNamespace(
            status=target_view_status,
            basis="explicit_printed_view_label",
            reason="",
            target_view=SimpleNamespace(
                page_uid=target_page or "",
                view_key=f"{target_page}-view",
                heading=target_heading,
                scope_kind="detail",
                scale_status="explicit",
                applicable_scales=(20,),
                namespaced_key=f"{target_page}/view",
            )
            if target_page and target_view
            else None,
            candidates=tuple(target_view_candidates),
        ),
        relationship_status=relationship_status,
        relationship_basis=relationship_basis,
        relationship_refusal_reason=refusal_reason,
        revision_relationship=revision_relationship,
        evidence_bbox=(10.0, 20.0, 100.0, 30.0),
        marker_bbox=(5.0, 5.0, 15.0, 15.0),
        marker_method="callout_marker_above",
        marker_confidence=0.8,
        context_text=context_text,
    )


def _projection(links):
    return SimpleNamespace(
        run_id="run-test",
        links=links,
        counts={
            "view_links_admitted": sum(
                1 for link in links if link.relationship_status == "admitted"
            ),
            "view_links_ambiguous": 0,
            "view_links_refused": 0,
            "view_links_unresolved": 0,
            "view_links_self": 0,
        },
        stale_evidence=False,
        stale_reasons=(),
    )


def _page_context():
    return {
        "source": {
            "page_index": 0,
            "rel_path": "source.pdf",
            "sha256": "source-sha",
            "size_bytes": 100,
            "frame": {},
        },
        "target": {
            "page_index": 0,
            "rel_path": "target.pdf",
            "sha256": "target-sha",
            "size_bytes": 100,
            "frame": {},
        },
        "variant": {
            "page_index": 0,
            "rel_path": "variant.pdf",
            "sha256": "variant-sha",
            "size_bytes": 100,
            "frame": {},
        },
    }


def _review(links, identities=None, references=None):
    identities = identities or [
        _identity("source", "21031-TC-902-20000-1-00-B41"),
        _identity("target", "21031-TC-902-20100-3-ZZ-020"),
        _identity("variant", "21031-TC-902-20100-3-S1-002"),
    ]
    return build_drawing_set_review(
        projection=_projection(links),
        identities=identities,
        page_context=_page_context(),
        reference_rows=references or {},
    )


def test_absent_target_is_grouped_once_per_target_not_per_occurrence():
    links = [
        _link(
            1,
            "source",
            raw="21031-TC-902-20200-3-20-002",
            page_status="target_absent",
            relationship_status="unresolved",
            target_view=False,
            source_view=True,
            target_view_status="unresolved",
            context_text="21031-TC-902-20200-3-20-002",
        ),
        _link(
            2,
            "source",
            raw="21031-TC-902-20200-3-20-002",
            page_status="target_absent",
            relationship_status="refused",
            target_view=False,
            source_view=False,
            target_view_status="unresolved",
            marker="2",
        ),
        _link(
            3,
            "source",
            raw="21031-TC-902-20200-3-20-002",
            page_status="target_absent",
            relationship_status="unresolved",
            target_view=False,
            source_view=True,
            target_view_status="unresolved",
            reference_type="body_standalone",
        ),
    ]
    review = _review(
        links,
        identities=[_identity("source", "21031-TC-902-20000-1-00-B41")],
    )
    assert review.counts["references_needing_review"] == 3
    assert review.counts["review_groups"] == 1
    group = review.groups[0]
    assert group.category == CATEGORY_NOT_SUPPLIED
    assert group.occurrence_count == 3
    assert group.source_drawing_count == 1
    assert group.evidence_state == "confirmed_package_observation"
    assert "ekki sönnun" in group.summary_is or "ekki fullyrðing" in group.summary_is
    assert "hönnun" in group.summary_is
    assert "villa" not in group.summary_is.lower()
    # The absent target is never invented as a navigable page.
    assert all(occ["target"] is None for occ in group.occurrences)
    assert len(group.issue_key) == 64
    assert review.to_dict()["version"] == DRAWING_SET_REVIEW_VERSION


def test_identifier_variant_is_a_review_question_not_a_confirmed_missing_deliverable():
    review = _review(
        [
            _link(
                4,
                "source",
                raw="21031-TC-902-20100-5-S1-002",
                page_status="target_absent",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="unresolved",
            )
        ]
    )
    group = review.groups[0]
    assert group.category == CATEGORY_IDENTIFIER_VARIANT
    assert group.target_availability == "supplied_variant_only"
    assert group.target_variant_identifiers == ("21031-TC-902-20100-3-S1-002",)
    assert group.evidence_state == "confirmed_printed_observation_review_question"
    assert "sama skjal" in group.summary_is


def test_reference_outside_project_series_is_not_asserted_as_missing():
    review = _review(
        [
            _link(
                5,
                "source",
                raw="31031-TC-902-20100-3-00-005",
                page_status="target_absent",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="unresolved",
            )
        ],
        identities=[
            _identity("source", "21031-TC-902-20000-1-00-B41"),
            _identity("variant", "21031-TC-902-20100-3-00-005"),
        ],
    )
    group = review.groups[0]
    assert group.category == CATEGORY_OUTSIDE_PROJECT
    assert "annað verk" in group.summary_is


def test_incomplete_identifier_is_not_treated_as_an_ambiguous_view():
    link = _link(
        6,
        "source",
        raw="21031-TC-902-20100-3-005",
        target_page=None,
        page_status="ambiguous",
        relationship_status="ambiguous",
        target_view=False,
        target_view_status="ambiguous",
    )
    review = _review([link])
    group = review.groups[0]
    assert group.category == CATEGORY_INCOMPLETE_IDENTIFIER
    assert group.evidence_state == "ambiguous_identifier"
    assert "of stutt" in group.summary_is


def test_target_view_not_located_groups_by_target_drawing_and_keeps_labels():
    links = [
        _link(
            7,
            "source",
            raw="21031-TC-902-20100-3-00-005",
            target_page="target",
            target_identifier="21031-TC-902-20100-3-ZZ-020",
            target_view=False,
            target_view_status="unresolved",
            relationship_status="unresolved",
            marker="1",
        ),
        _link(
            8,
            "source",
            raw="21031-TC-902-20100-3-00-005",
            target_page="target",
            target_identifier="21031-TC-902-20100-3-ZZ-020",
            target_view=False,
            target_view_status="unresolved",
            relationship_status="unresolved",
            marker="2",
        ),
    ]
    review = _review(links)
    assert review.counts["review_groups"] == 1
    group = review.groups[0]
    assert group.category == CATEGORY_TARGET_VIEW_NOT_LOCATED
    assert group.occurrence_count == 2
    assert group.distinct_marker_labels == ("1", "2")
    assert group.target_availability == "supplied_exact"
    assert group.evidence_state == "open_review_question"
    assert "ekki sönnun" in group.summary_is
    assert all(occ["target"] is not None for occ in group.occurrences)


def test_source_view_unresolved_is_primary_and_not_double_counted():
    review = _review(
        [
            _link(
                9,
                "source",
                raw="21031-TC-902-20100-3-00-005",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                source_view=False,
                target_view=False,
                target_view_status="unresolved",
                relationship_status="refused",
                relationship_basis="source_view_unresolved",
                refusal_reason="the source callout could not be assigned to a grounded source view without guessing",
            ),
            _link(
                10,
                "source",
                raw="21031-TC-902-20200-3-20-002",
                page_status="target_absent",
                relationship_status="refused",
                source_view=False,
                target_view=False,
                target_view_status="unresolved",
                relationship_basis="source_view_unresolved",
            ),
        ]
    )
    assert review.counts["review_groups"] == 2
    assert {group.category for group in review.groups} == {
        CATEGORY_SOURCE_VIEW_NOT_GROUNDED,
        CATEGORY_NOT_SUPPLIED,
    }
    assert review.counts["references_needing_review"] == 2


def test_present_non_callout_document_reference_is_resolved_not_an_issue():
    review = _review(
        [
            _link(
                11,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                reference_type="note_reference",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="not_applicable",
            )
        ]
    )
    assert review.counts["document_references_resolved"] == 1
    assert review.counts["references_needing_review"] == 0
    assert review.groups == ()


def test_title_block_and_self_references_are_excluded_from_package_issues():
    review = _review(
        [
            _link(
                12,
                "source",
                raw="21031-TC-902-20000-1-00-B41",
                reference_type="title_block_identity",
                page_status="resolved_self",
                relationship_status="unresolved",
                source_view=False,
                target_view=False,
                target_view_status="not_applicable",
            ),
            _link(
                13,
                "source",
                raw="21031-TC-902-20000-1-00-B41",
                page_status="resolved_self",
                relationship_status="self_reference",
                source_view=True,
                target_view=True,
            ),
        ]
    )
    assert review.counts["title_block_identity_records"] == 1
    assert review.counts["self_reference_records"] == 1
    assert review.counts["references_needing_review"] == 0


def test_admitted_cross_drawing_revision_difference_is_navigation_not_revision_conflict():
    # GENERALIZATION-4H: the view-reference layer admits a printed callout
    # between two independent printed drawings even when their revisions differ.
    # That is navigation evidence, not revision-authority conflict, so the
    # drawing-set review must not re-open it as an unresolved revision question.
    review = _review(
        [
            _link(
                140,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                source_revision="T02",
                target_revision="T01",
                relationship_status="admitted",
                relationship_basis=(
                    "printed_callout_and_unique_target_view_label_"
                    "cross_drawing_revision_difference"
                ),
                revision_relationship="different_drawings",
            )
        ]
    )
    assert review.counts["revision_conflict_records"] == 0
    assert review.counts["view_references_resolved"] == 1
    assert not review.groups


def test_revision_conflict_is_explicitly_unresolved():
    review = _review(
        [
            _link(
                14,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                source_revision="T02",
                target_revision="T01",
                relationship_status="refused",
                relationship_basis="source_target_revision_mismatch",
                refusal_reason="source revision T02 and target revision T01 differ",
            )
        ]
    )
    group = review.groups[0]
    assert group.category == CATEGORY_REVISION_UNRESOLVED
    assert group.evidence_state == "open_review_question"


def test_issue_identity_is_stable_across_replay():
    links = [
        _link(
            15,
            "source",
            raw="21031-TC-902-20200-3-50-002",
            page_status="target_absent",
            relationship_status="unresolved",
            target_view=False,
            target_view_status="unresolved",
        )
    ]
    first = _review(links)
    second = _review(links)
    assert first.groups[0].issue_key == second.groups[0].issue_key
    assert first.groups[0].to_dict() == second.groups[0].to_dict()


def test_ordinary_dimensions_scale_legends_and_sheet_numbers_are_not_identifiers():
    assert find_identifiers(TEKLA_IS, "200  25  1:50  B41  300x300 mm") == []
    assert find_identifiers(TEKLA_IS, "K10  Ø16 c/c 200") == []
    assert find_identifiers(TEKLA_IS, "21031-TC-902-20200-3-20-002") == [
        (0, 27, "21031-TC-902-20200-3-20-002")
    ]


def test_accounting_adds_up_for_absent_self_resolved_and_issue_records():
    identities = [
        _identity("source", "21031-TC-902-20000-1-00-B41"),
        _identity("target", "21031-TC-902-20100-3-ZZ-020"),
    ]
    links = [
        _link(16, "source", raw="21031-TC-902-20100-3-ZZ-020", target_page="target", target_identifier="21031-TC-902-20100-3-ZZ-020"),
        _link(17, "source", raw="21031-TC-902-20000-1-00-B41", page_status="resolved_self", relationship_status="self_reference"),
        _link(18, "source", raw="21031-TC-902-20200-3-20-002", page_status="target_absent", relationship_status="unresolved", target_view=False, target_view_status="unresolved"),
        _link(19, "source", raw="21031-TC-902-20000-1-00-B41", reference_type="title_block_identity", page_status="resolved_self", relationship_status="unresolved", source_view=False, target_view=False, target_view_status="not_applicable"),
    ]
    review = _review(links, identities=identities)
    counts = review.counts
    assert counts["evaluated_reference_records"] == 4
    assert counts["accounted_reference_records"] == 4
    assert counts["references_needing_review"] == 1
    assert counts["self_reference_records"] == 1
    assert counts["title_block_identity_records"] == 1
    assert counts["view_references_resolved"] == 1


def test_insufficient_target_is_a_review_question_not_absent_or_present():
    review = _review(
        [
            _link(
                20,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                page_status="insufficient",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="unresolved",
            )
        ]
    )
    group = review.groups[0]
    assert group.category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE
    assert group.target_availability == "unresolved"
    assert group.occurrences[0]["target"] is None
    assert "ófullnægjandi" in group.summary_is
    assert "villa" not in group.summary_is.lower()


def test_pending_non_callout_is_not_counted_as_resolved_document_reference():
    review = _review(
        [
            _link(
                21,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                page_status="pending",
                relationship_status="unresolved",
                reference_type="note_reference",
                target_view=False,
                target_view_status="not_applicable",
            )
        ]
    )
    assert review.counts.get("document_references_resolved", 0) == 0
    assert review.counts["references_needing_review"] == 1
    assert review.groups[0].category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE


def test_duplicate_supplied_identifier_is_not_reported_as_exact():
    identities = [
        _identity("source", "21031-TC-902-20000-1-00-B41"),
        _identity("target", "21031-TC-902-20100-3-ZZ-020"),
        _identity("target2", "21031-TC-902-20100-3-ZZ-020"),
    ]
    review = _review(
        [
            _link(
                22,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                page_status="ambiguous",
                relationship_status="ambiguous",
                target_view=False,
                target_view_status="ambiguous",
            )
        ],
        identities=identities,
    )
    group = review.groups[0]
    assert group.target_availability == "ambiguous_multiple_supplied"
    assert group.occurrences[0]["target"] is None


def test_generic_callout_label_is_ambiguous_not_a_missing_target_view():
    review = _review(
        [
            _link(
                23,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                target_view=False,
                target_view_status="not_applicable",
                relationship_status="refused",
                relationship_basis="generic_printed_view_label",
                refusal_reason="the printed callout label is generic",
            )
        ]
    )
    group = review.groups[0]
    assert group.category == CATEGORY_AMBIGUOUS_VIEW
    assert group.evidence_state == "ambiguous_evidence"
    assert "sýn" in group.summary_is.lower()


def test_source_group_keeps_all_target_drawings_when_it_spans_several():
    review = _review(
        [
            _link(
                24,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                source_view=False,
                target_view=False,
                target_view_status="unresolved",
                relationship_status="refused",
                relationship_basis="source_view_unresolved",
            ),
            _link(
                25,
                "source",
                raw="21031-TC-902-20100-3-00-005",
                target_page="variant",
                target_identifier="21031-TC-902-20100-3-S1-002",
                source_view=False,
                target_view=False,
                target_view_status="unresolved",
                relationship_status="refused",
                relationship_basis="source_view_unresolved",
            ),
        ]
    )
    group = review.groups[0]
    assert group.category == CATEGORY_SOURCE_VIEW_NOT_GROUNDED
    assert group.target_drawing_identifier is None
    assert group.target_drawing_identifiers == (
        "21031-TC-902-20100-3-S1-002",
        "21031-TC-902-20100-3-ZZ-020",
    )
    assert "2 markteikningar" in group.summary_is
    source_category = next(c for c in review.categories if c["category"] == CATEGORY_SOURCE_VIEW_NOT_GROUNDED)
    assert source_category["distinct_target_count"] == 2


def test_limitations_use_actual_supplied_count_not_a_hard_coded_project():
    review = _review(
        [
            _link(
                26,
                "source",
                raw="21031-TC-902-20200-3-20-002",
                page_status="target_absent",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="unresolved",
            )
        ]
    )
    limitations = " ".join(review.limitations)
    assert "3 skráðar teikningar" in limitations
    assert "116" not in limitations


def test_target_absent_is_never_reported_as_supplied_even_with_inconsistent_evidence():
    review = _review(
        [
            _link(
                27,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                page_status="target_absent",
                relationship_status="unresolved",
                target_view=False,
                target_view_status="unresolved",
            )
        ],
        identities=[
            _identity("source", "21031-TC-902-20000-1-00-B41"),
            _identity("target", "21031-TC-902-20100-3-ZZ-020"),
        ],
    )
    group = review.groups[0]
    assert group.category == CATEGORY_NOT_SUPPLIED
    assert group.target_availability in {"not_supplied", "supplied_variant_only"}
    assert group.target_availability != "supplied_exact"
    assert group.occurrences[0]["target"] is None


def test_category_specific_why_text_is_not_the_generic_fallback():
    source = _review(
        [
            _link(
                28,
                "source",
                raw="21031-TC-902-20100-3-ZZ-020",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                source_view=False,
                target_view=False,
                target_view_status="unresolved",
                relationship_status="refused",
                relationship_basis="source_view_unresolved",
                refusal_reason="the source callout could not be assigned to a grounded source view without guessing",
            )
        ]
    ).groups[0]
    target_view = _review(
        [
            _link(
                29,
                "source",
                raw="21031-TC-902-20100-3-00-005",
                target_page="target",
                target_identifier="21031-TC-902-20100-3-ZZ-020",
                target_view=False,
                target_view_status="unresolved",
                relationship_status="unresolved",
                relationship_basis="no_printed_view_label_match",
            )
        ]
    ).groups[0]
    assert "ágiskun" in source.why_is
    assert "fyrirsögn" in target_view.why_is
    assert "Nákvæm tæknileg ástæða" not in source.why_is
    assert "Nákvæm tæknileg ástæða" not in target_view.why_is


def test_segment_count_tie_is_deterministic_across_hash_seeds():
    import os
    import subprocess
    import sys
    from pathlib import Path

    code = r"""
from tests.test_drawing_set_review import _link, _review, _identity
review = _review(
    [
        _link(
            30,
            "source",
            raw="21031-TC-902-20100-3-005",
            page_status="ambiguous",
            relationship_status="ambiguous",
            target_view=False,
            target_view_status="ambiguous",
        )
    ],
    identities=[
        _identity("source", "21031-TC-902-20000-1-00-B41"),
        _identity("partial", "21031-TC-902-20100-3-005"),
    ],
)
print(review.groups[0].category)
"""
    outputs = []
    for seed in ("0", "1", "2", "3"):
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = seed
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(Path(__file__).resolve().parents[1]),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        assert proc.returncode == 0, proc.stderr
        outputs.append(proc.stdout.strip())
    assert len(set(outputs)) == 1
    assert outputs[0] == CATEGORY_AMBIGUOUS_TARGET
