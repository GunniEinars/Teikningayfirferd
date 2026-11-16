"""Deterministic branch cases for EV-15B-3c (cover, summaries, issue groups,
package review and finding/evidence blocks).

Each case calls the real, un-converted producer with hand-built data and records
every text/table/key-value line it emits, through a no-drawing writer. The golden
captured BEFORE the conversion proves that ``locale="is"`` still reproduces the
Icelandic byte for byte. No database, no drawing, no network.
"""
from __future__ import annotations

import inspect
import json

GENERATED_AT = "01.01.2026 00:00"


def _call(fn, *args, locale: str = "is", **kwargs):
    """Call a producer with ``locale`` once the converted version accepts it.

    The golden is captured from the un-converted producer, which has no locale
    parameter; the same harness then exercises the locale path after conversion.
    """
    if "locale" in inspect.signature(fn).parameters:
        return fn(*args, locale=locale, **kwargs)
    return fn(*args, **kwargs)


class _Page:
    def draw_rect(self, *args, **kwargs) -> None:  # noqa: D401 - no-op
        pass

    def draw_circle(self, *args, **kwargs) -> None:
        pass

    def draw_line(self, *args, **kwargs) -> None:
        pass


class _Fonts:
    reg_name = "reg"
    bold_name = "bold"

    def insert(self, page, point, text, **kwargs) -> None:
        _RECORD.append(str(text))


_RECORD: list[str] = []


class _RecordingWriter:
    """A writer that records the text it is asked to draw and draws nothing."""

    def __init__(self, template: str = "default") -> None:
        import fitz

        self.fitz = fitz
        self.template = template
        self.page = _Page()
        self.fonts = _Fonts()
        self.y = 0.0

    # -- drawing surface -------------------------------------------------
    def text(self, text, **kwargs) -> None:
        _RECORD.append(str(text))

    def heading(self, text, **kwargs) -> None:
        _RECORD.append(str(text))

    def callout(self, text, **kwargs) -> None:
        _RECORD.append(str(text))

    def table(self, headers, rows, widths=None, size=None) -> None:
        _RECORD.append("|".join(str(h) for h in headers))
        for row in rows:
            _RECORD.append("|".join(str(cell) for cell in row))

    def key_values(self, pairs) -> None:
        for label, value in pairs:
            _RECORD.append(f"{label}={value}")

    def image(self, image_bytes, img_width, img_height, caption, max_h=None):
        _RECORD.append(str(caption))
        return (0.0, 0.0, 1.0, 1.0)

    def new_page(self) -> None:
        pass

    def ensure(self, height) -> None:
        pass

    def wrap(self, text, width, size):
        return [str(text)]

    def _fit(self, text, size, bold, width):
        return str(text)


class _StubRendered:
    image_bytes = b"x"
    img_width = 10
    img_height = 10

    def pdf_to_pixel(self, x, y):
        return (0.0, 0.0)


class _StubRenderer:
    images_emitted = 1
    unavailable = 0

    def __init__(self, empty: bool = False) -> None:
        self.empty = empty

    def render_side(self, side):
        if self.empty:
            return None
        return {
            "rendered": _StubRendered(),
            "status": "exact",
            "rect": None,
            "anchor": (0.0, 0.0),
        }


def _emit(fn) -> dict[str, str]:
    _RECORD.clear()
    fn()
    return {"out": "\n".join(_RECORD)}


# ---------------------------------------------------------------------------
# Cover
# ---------------------------------------------------------------------------
def _options(locale: str = "is", **over):
    from bim_engine import report_pdf as rp

    return rp.ReportOptions(locale=locale, **over)


def _cover_data() -> dict:
    return {
        "project": {
            "name": "Project A",
            "number": "10001",
            "discipline": "Structural",
            "stage": "Construction",
        },
        "drawing_set": {"file_count": 3, "page_count": 12},
        "included": [{"finding_id": 1}, {"finding_id": 2}],
        "run_id": "run-1",
    }


def _cover_default(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    options = _options(locale, scope="all", generated_by="Reviewer")
    return _emit(
        lambda: rp._cover(
            w, _cover_data(), options, GENERATED_AT, "01",
            title="Report title", subtitle="Report subtitle",
        )
    )


def _cover_verkis(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter(template=rp.TEMPLATE_VERKIS)
    options = _options(
        locale, scope="confirmed", generated_by="Reviewer",
        template=rp.TEMPLATE_VERKIS, company_name="Company",
    )
    return _emit(
        lambda: rp._cover(
            w, _cover_data(), options, GENERATED_AT, "02",
            title="Report title", subtitle="Report subtitle",
        )
    )


def _cover_unnamed(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    data = {
        "project": {},
        "drawing_set": {"file_count": 0, "page_count": 0},
        "included": [],
        "run_id": None,
    }
    options = _options(locale, scope="all")
    return _emit(
        lambda: rp._cover(
            w, data, options, GENERATED_AT, "01",
            title="Report title", subtitle="Report subtitle",
        )
    )


def _cover_scope_preset(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    options = _options(locale, scope="reviewed_incl_stale")
    return _emit(
        lambda: rp._cover(
            w, _cover_data(), options, GENERATED_AT, "03",
            title="Report title", subtitle="Report subtitle",
        )
    )


# ---------------------------------------------------------------------------
# Summaries / helpers
# ---------------------------------------------------------------------------
def _comparison_subject(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    items = {
        "subject_duplicate_direction": {
            "scope": "duplicate_submission_type_level",
            "direction": "horizontal",
        },
        "subject_duplicate_no_direction": {
            "scope": "duplicate_submission_type_level",
            "direction": "not_applicable",
        },
        "subject_element_direction": {
            "element_identifier": "E-1",
            "direction": "vertical",
        },
        "subject_property": {"property_name": "cross_section_width"},
        "subject_type": {"comparison_type": "drawing_view_identifier"},
        "subject_unknown": {"comparison_type": ""},
    }
    return {"text": _call(rp._comparison_subject, items[name], locale=locale)}


def _comparison_subject_rows(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    comparisons = {
        "items": [
            {
                "scope": "duplicate_submission_type_level",
                "comparison_state": "comparable_equal",
                "source_identifier": "A-101",
                "target_identifier": "A-102",
                "machine_stale": False,
            },
            {
                "element_identifier": "E-1",
                "comparison_state": "comparable_different",
                "source_identifier": "A-101",
                "target_identifier": "A-102",
                "machine_stale": False,
            },
            {
                "element_identifier": "E-1",
                "comparison_state": "comparable_equal",
                "source_identifier": "A-101",
                "target_identifier": "A-102",
                "machine_stale": True,
            },
        ]
    }
    return {
        "rows": json.dumps(
            _call(rp._comparison_subject_rows, comparisons, locale=locale),
            ensure_ascii=False,
            sort_keys=True,
        )
    }


def _finding_category_rows(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    items = [
        {
            "group": "unreviewed",
            "category": "conflicting_marker_target",
            "title_is": "Titill",
            "title_en": "Title",
            "summary_is": "Samantekt",
            "summary_en": "Summary",
        },
        {
            "group": "investigation",
            "category": "dimension_chain_member_contradiction",
            "title_is": None,
            "title_en": None,
            "summary_is": "Önnur samantekt",
            "summary_en": "Another summary",
        },
        {
            "group": "confirmed",
            "category": "future_category",
            "title_is": None,
            "title_en": None,
            "summary_is": None,
            "summary_en": None,
        },
        {"group": "rejected", "category": "conflicting_marker_target"},
    ]
    if name == "category_unknown_fallback":
        items = [
            {"group": "unreviewed", "category": "", "title_is": None,
             "summary_is": None},
        ]
    return {
        "rows": json.dumps(
            _call(rp._finding_category_rows, {"included": items}, locale=locale),
            ensure_ascii=False,
            sort_keys=True,
        )
    }


def _count_values(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {
        "zero": _call(rp._count_is, 0, locale=locale),
        "grouped": _call(rp._count_is, 1234, locale=locale),
        "invalid": _call(rp._count_is, None, locale=locale),
    }


# ---------------------------------------------------------------------------
# Issue groups
# ---------------------------------------------------------------------------
def _group(**over) -> dict:
    group = {
        "issue_key": "rule:1",
        "member_keys": ["phase3_finding:1", "phase3_finding:2"],
        "occurrence_count": 2,
        "subject_is": "Efni",
        "subject_en": "Subject",
        "title_is": "Titill",
        "title_en": "Title",
        "category": "conflicting_marker_target",
        "issue_class": "engineering",
        "affected_drawing_count": 2,
        "affected_source_documents": ["a.pdf"],
        "review_state": "unreviewed",
        "current_count": 2,
        "stale_count": 1,
        "package_context": "Samhengi",
        "package_context_en": "Context",
    }
    group.update(over)
    return group


def _issue_group_rows(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    groups = [
        _group(),
        _group(
            issue_key="rule:2",
            member_keys=["phase3_finding:3"],
            occurrence_count=1,
            subject_is=None,
            subject_en=None,
            title_is="Annar titill",
            title_en="Another title",
            category="future_category",
            issue_class="future_class",
            review_state="future_state",
        ),
    ]
    data = {"finding_issue_groups": groups}
    return {
        "rows": json.dumps(
            _call(rp._issue_group_rows, data, locale=locale),
            ensure_ascii=False,
            sort_keys=True,
        )
    }


def _occurrence_data() -> dict:
    included = [
        {
            "kind": "phase3_finding",
            "finding_id": 1,
            "issue_key": "rule:1",
            "issue_occurrence_count": 2,
            "source_identifier": "A-101",
            "review_status": "unreviewed",
            "machine_stale": False,
            "evidence": {"target": {"drawing_identifier": "A-102"}},
            "title_is": "Titill",
        },
        {
            "kind": "phase3_finding",
            "finding_id": 2,
            "issue_key": "rule:1",
            "issue_occurrence_count": 2,
            "source_identifier": None,
            "review_status": "future_state",
            "machine_stale": True,
            "evidence": {},
            "title_is": "Titill 2",
        },
    ]
    return {
        "included": included,
        "finding_issue_groups": [_group()],
        "issue_group_by_key": {"rule:1": _group()},
    }


def _issue_occurrence_index(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    return _emit(
        lambda: _call(rp._issue_occurrence_index_section, w, _occurrence_data(),
                      locale=locale)
    )


def _issue_group_section(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    data = _occurrence_data()
    data["issue_grouping"] = {"stale_occurrences": 1}
    data["inventory"] = {
        "document_role_summary": {"compiled_or_repeated_candidate": 2}
    }
    detailed = name == "issue_group_detailed"
    if name == "issue_group_management_more":
        groups = []
        included = []
        for index in range(30):
            key = f"rule:{index}"
            groups.append(
                _group(
                    issue_key=key,
                    member_keys=[f"phase3_finding:{index + 1}"],
                    occurrence_count=1,
                    subject_is=f"Efni {index}",
                    subject_en=f"Subject {index}",
                )
            )
            included.append(
                {
                    "kind": "phase3_finding",
                    "finding_id": index + 1,
                    "issue_key": key,
                    "review_status": "unreviewed",
                }
            )
        data["finding_issue_groups"] = groups
        data["included"] = included
        data.pop("issue_grouping", None)
        data.pop("inventory", None)
    w = _RecordingWriter()
    return _emit(
        lambda: _call(rp._issue_group_section, w, data, detailed=detailed,
                      locale=locale)
    )


# ---------------------------------------------------------------------------
# Package review
# ---------------------------------------------------------------------------
def _package_review(available: bool = True) -> dict:
    if not available:
        return {
            "available": False,
            "reason": None,
        }
    return {
        "available": True,
        "counts": {
            "supplied_drawings": 12,
            "evaluated_reference_records": 30,
            "review_groups": 4,
            "references_needing_review": 6,
            "distinct_targets_not_supplied": 2,
            "not_supplied_location_count": 3,
            "ambiguous_reference_records": 1,
            "target_view_not_located_records": 2,
            "source_view_unresolved_records": 1,
            "accounted_reference_records": 30,
            "printed_reference_records": 40,
            "callout_reference_records": 10,
            "other_printed_reference_records": 5,
            "references_resolved_total": 20,
            "view_links_admitted": 8,
        },
        "categories": [
            {
                "category": "target_view_not_located",
                "title_is": "Flokkur",
                "title_en": "Category",
                "description_is": "Lýsing",
                "description_en": "Description",
                "group_count": 2,
                "occurrence_count": 3,
                "source_drawing_count": 2,
                "distinct_target_count": 1,
            },
            {
                "category": "reachable_nil_group",
                "title_is": "Óþekktur flokkur",
                "title_en": "Unknown category",
                "description_is": "Lýsing 2",
                "description_en": "Description 2",
                "group_count": 0,
            },
        ],
        "groups": [
            _package_group("A-101", "A-201"),
            _package_group("A-102", "A-202"),
        ],
    }


def _package_group(source_id: str, target_id: str) -> dict:
    return {
        "title_is": "Hópur",
        "title_en": "Group",
        "category": "target_view_not_located",
        "category_title_is": "Tegund",
        "category_title_en": "Type",
        "issue_key": f"ref:{source_id}",
        "target_drawing_identifiers": [target_id],
        "target_availability": "not_supplied",
        "occurrence_count": 1,
        "source_drawing_count": 1,
        "evidence_state": "open_review_question",
        "review_status": "unreviewed",
        "checked_is": "Athugað",
        "checked_en": "Checked",
        "why_is": "Af hverju",
        "why_en": "Why",
        "resolve_with_is": "Hvað þarf",
        "resolve_with_en": "What is needed",
        "occurrences": [
            {
                "reference_id": "r1",
                "printed_reference": "A-201",
                "source": {
                    "drawing_identifier": source_id,
                    "rel_path": "sub/a.pdf",
                    "page_index": 0,
                    "heading": "View",
                    "evidence_bbox": [1, 2, 3, 4],
                    "page_uid": "puid-1",
                },
                "target": {"drawing_identifier": target_id},
            }
        ],
    }


def _package_summary(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    return _emit(
        lambda: _call(rp._package_review_summary, w, _package_review(),
                      locale=locale)
    )


def _package_section(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    data = {"drawing_set_review": _package_review(name != "package_unavailable")}
    options = _options(
        locale, scope="all", include_evidence=name == "package_images"
    )
    renderer = _StubRenderer(empty=name == "package_images_empty")
    detailed = name != "package_management"
    if name == "package_management_more":
        group = _package_group("A-101", "A-201")
        data["drawing_set_review"]["groups"] = [dict(group) for _ in range(14)]
    return _emit(
        lambda: rp._package_review_section(
            w, data, options, renderer if options.include_evidence else None,
            rp.Fonts(), detailed=detailed,
        )
    )


# ---------------------------------------------------------------------------
# Finding block / evidence
# ---------------------------------------------------------------------------
def _evidence_side(**over) -> dict:
    side = {
        "location": {"status": "exact", "source_text": "40 mm"},
        "pdf": {"rel_path": "sub/a.pdf", "available": True},
        "drawing_identifier": "A-101",
        "page_index": 0,
        "evidence_role": "evidence",
        "observed_evidence": True,
    }
    side.update(over)
    return side


def _finding_item(**over) -> dict:
    item = {
        "finding_id": 7,
        "kind": "phase3_finding",
        "origin": "rule_engine",
        "category": "conflicting_marker_target",
        "severity": "inquiry",
        "confidence": "possible_inconsistency",
        "review_status": "unreviewed",
        "test": True,
        "reviewed_by": None,
        "reviewed_at": None,
        "review_note": None,
        "title_is": "Titill",
        "title_en": "Title",
        "summary_is": "Samantekt",
        "summary_en": "Summary",
        "detail_is": "Smáatriði",
        "detail_en": "Detail",
        "uncertainty_is": "Óvissa",
        "uncertainty_en": "Uncertainty",
        "evidence": {
            "source_locations": [_evidence_side()],
            "target_locations": [
                _evidence_side(
                    location={"status": "sheet_only"},
                    pdf={"rel_path": "sub/b.pdf", "available": False},
                    drawing_identifier="A-102",
                    page_index=1,
                    observed_evidence=False,
                    evidence_role="target_reference",
                    reference_resolution={
                        "status": "missing",
                        "label_is": "Verkefnanúmer passar ekki (hugsanleg prentvilla)",
                        "label_en": "Project number does not match (possible printing error)",
                        "pdf_available": False,
                    },
                )
            ],
        },
    }
    item.update(over)
    return item


def _finding_data(item: dict, *, audit: bool = True, events: bool = True) -> dict:
    history = []
    if events:
        history = [
            {
                "reviewed_at": "2026-01-01T00:00:00+00:00",
                "new_status": "accepted",
                "reviewed_by": "Reviewer",
                "note": "Note",
            }
        ]
    return {
        "history_by_key": {f"{item['kind']}:{item['finding_id']}": history},
        "review_history": {"audit_events_available": True},
    }


def _finding_block(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    options = _options(locale, scope="all", include_evidence=False)
    if name == "finding_block_chain":
        item = _finding_item(
            chain_member={
                "member": {"printed_text": "1200", "geometric_mm": 1200.0},
                "overall": {"printed_text": "3000", "geometric_sum_mm": 3000.4},
            },
            review_status="deferred",
            reviewed_by="Reviewer",
            reviewed_at="2026-01-01T00:00:00+00:00",
            review_note="Note",
            duplicate_claims=[{"source": "v2"}],
        )
    elif name == "finding_block_cross_view":
        item = _finding_item(
            origin="native_dimension_comparison",
            category="dimension_chain_member_contradiction",
            cross_view={
                "property_name": "cross_section_width",
                "element_identifier": "E-1",
                "drawing_identifier": "A-101",
                "page_index": 0,
                "direction": "horizontal",
                "rel_path": "sub/a.pdf",
                "source": {"view_heading": "View A", "chain_key": "chain-1"},
                "target": {"view_key": "view-b", "chain_key": "chain-2"},
                "attribution_consistent": False,
            },
            category_override=None,
        )
    elif name == "finding_block_revision_pair":
        item = _finding_item(
            origin="v2_deterministic_comparison",
            category="revision_dimension_change",
            revision_pair={
                "property_name": "cross_section_width",
                "element_identifier": "E-1",
                "base_identifier": "A-100",
                "direction": "horizontal",
                "revision_order_known": False,
                "attribution_consistent": True,
                "delta": -50.0,
                "source": {
                    "revision": "1",
                    "value": 1200,
                    "unit": "mm",
                    "page_index": 0,
                    "pdf_x": 1.0,
                    "pdf_y": 2.0,
                    "rel_path": "a.pdf",
                },
                "target": {
                    "revision": "2",
                    "value": 1250,
                    "unit": "mm",
                    "page_index": 1,
                },
                "identity_evidence": {
                    "source": {
                        "printed_titleblock_identifier": "A-100",
                        "agreement": "yes",
                    },
                    "target": {
                        "printed_titleblock_identifier": "A-100",
                        "agreement": "yes",
                    },
                    "ambiguity_evaluated": True,
                    "competing_titleblock_identifiers": [],
                },
            },
        )
    else:  # phase3, no optional block
        item = _finding_item()
    data = _finding_data(item)
    if name == "finding_block_phase4":
        item.update(
            kind="visual_finding",
            origin="visual_model",
            category="visual_other",
            severity="warning",
            confidence="requires_visual_review",
            review_status="accepted",
            reviewed_by="Reviewer",
            reviewed_at="2026-01-01T00:00:00+00:00",
            review_note="Note",
        )
        data = _finding_data(item, events=False)
    if name == "finding_block_history_unavailable":
        data["review_history"] = {"audit_events_available": False}
    return _emit(
        lambda: rp._finding_block(w, item, data, options, None, w.fonts)
    )


def _evidence_text(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    if name == "evidence_observed":
        item = {"evidence": {
            "source_locations": [_evidence_side()],
            "target_locations": [_evidence_side(
                drawing_identifier="A-102", evidence_role="reference",
            )],
        }}
    elif name == "evidence_context":
        item = _finding_item()  # includes a context-only target
    else:
        item = {"evidence": {
            "source_locations": [_evidence_side(
                evidence_role="future_kind", location={"status": "future_state"},
            )],
            "target_locations": [],
        }}
    return _emit(lambda: _call(rp._evidence_text, w, item, locale=locale))


def _evidence_images(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    w = _RecordingWriter()
    item = _finding_item()
    if name == "evidence_images_empty":
        return _emit(
            lambda: _call(rp._evidence_images, w, item, _StubRenderer(empty=True),
                          locale=locale)
        )
    return _emit(
        lambda: _call(rp._evidence_images, w, item, _StubRenderer(), locale=locale)
    )


# ---------------------------------------------------------------------------
# Case registry
# ---------------------------------------------------------------------------
_CASES = {
    "cover_default": _cover_default,
    "cover_verkis": _cover_verkis,
    "cover_unnamed": _cover_unnamed,
    "cover_scope_preset": _cover_scope_preset,
    "subject_duplicate_direction": _comparison_subject,
    "subject_duplicate_no_direction": _comparison_subject,
    "subject_element_direction": _comparison_subject,
    "subject_property": _comparison_subject,
    "subject_type": _comparison_subject,
    "subject_unknown": _comparison_subject,
    "subject_rows": _comparison_subject_rows,
    "category_rows": _finding_category_rows,
    "category_unknown_fallback": _finding_category_rows,
    "count_values": _count_values,
    "issue_group_rows": _issue_group_rows,
    "issue_occurrence_index": _issue_occurrence_index,
    "issue_group_detailed": _issue_group_section,
    "issue_group_management": _issue_group_section,
    "issue_group_management_more": _issue_group_section,
    "package_summary": _package_summary,
    "package_unavailable": _package_section,
    "package_detailed": _package_section,
    "package_management": _package_section,
    "package_management_more": _package_section,
    "package_images": _package_section,
    "package_images_empty": _package_section,
    "finding_block_phase3": _finding_block,
    "finding_block_phase4": _finding_block,
    "finding_block_chain": _finding_block,
    "finding_block_cross_view": _finding_block,
    "finding_block_revision_pair": _finding_block,
    "finding_block_history_unavailable": _finding_block,
    "evidence_observed": _evidence_text,
    "evidence_context": _evidence_text,
    "evidence_unknown": _evidence_text,
    "evidence_images": _evidence_images,
    "evidence_images_empty": _evidence_images,
}

NAMES = tuple(sorted(_CASES))


def run_case(name: str, locale: str = "is") -> dict[str, str]:
    """Call one real producer; ``locale`` is honoured after the conversion."""
    if name not in _CASES:
        raise KeyError(name)
    return _CASES[name](name, locale)
