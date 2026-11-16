"""Deterministic branch cases for EV-15B-3d (AI section, input accountability,
the management report and the report footer).

Each case calls the real, un-converted producer with hand-built data and records
every text/table/key-value/caption line it emits, through a no-drawing writer.
The golden captured BEFORE the conversion proves that ``locale="is"`` still
reproduces the Icelandic byte for byte. No database, no drawing, no network.

``locale`` is threaded through by the producers after conversion; before that the
locale argument is simply ignored (the golden is captured in Icelandic only).
"""
from __future__ import annotations

import inspect

FINISH_DATE = "01.01.2026 00:00"

#: Text that legitimately keeps Icelandic letters in an English report and is not
#: producer prose: the synthetic limitation sentences (data produced by other
#: modules and carried through verbatim) and the product/company proper names.
DATA_TEXT = (
    "Fyrsta takmörkun skýrslunnar.",
    "Önnur takmörkun skýrslunnar.",
    "Fyrsta takmörkun.",
    "Önnur takmörkun.",
    "Þriðja takmörkun.",
    "Fjórða takmörkun.",
    "Fimmta takmörkun.",
    "Sjötta takmörkun.",
    "Sjöunda takmörkun er ekki sýnd.",
    "Fyrsta takmörkun",
    "Önnur takmörkun",
    "Þriðja takmörkun",
    "Fjórða takmörkun",
    "Fimmta takmörkun",
    "Sjötta takmörkun",
    "Teikningayfirferð",
    "Verkís hf.",
)


def _call(fn, *args, locale: str = "is", **kwargs):
    """Call a producer with ``locale`` once the converted version accepts it."""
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
        return (0.0, 0.0, 10.0, 10.0)

    def finish(self, banner, footer_left, footer_right, *, header=None) -> None:
        _RECORD.append(f"banner={banner}")
        _RECORD.append(f"footer_left={footer_left}")
        _RECORD.append(f"footer_right={footer_right}")
        if header:
            _RECORD.append(f"header_title={header.get('title')}")
            _RECORD.append(f"header_subtitle={header.get('subtitle')}")
            for label, value in header.get("meta") or []:
                _RECORD.append(f"meta={label}={value}")

    def new_page(self) -> None:
        pass

    def ensure(self, height) -> None:
        pass


class _StubRendered:
    image_bytes = b"x"
    img_width = 10
    img_height = 10

    def pdf_to_pixel(self, x, y):
        return (0.0, 0.0)


class _StubRenderer:
    images_emitted = 1
    unavailable = 0

    def render_side(self, side):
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


def _options(locale: str = "is", **over):
    from bim_engine import report_pdf as rp

    return rp.ReportOptions(locale=locale, **over)


# ---------------------------------------------------------------------------
# AI / provider section
# ---------------------------------------------------------------------------
def _ai_data(locale: str = "is", **over) -> dict:
    data = {
        "scope": {"locale": locale},
        "locale": locale,
        "ai": {"provider_state": "offline_local"},
        "analysis": {},
        "analysis_mode": {},
    }
    data.update(over)
    return data


_AI_STATES = {
    "external_full": {
        "ai": {
            "provider_state": "external_confirmed",
            "external_provider_responses": 4,
            "http_status_counts": {"200": 3, "429": 1},
            "external_parsed_ok_responses": 2,
            "local_refused_provider_responses": 1,
            "scripted_provider_responses": 0,
            "visual_findings": 5,
            "ocr_assisted_findings": 2,
            "model_observations": 9,
            "provider_usage": {"input_tokens": 1200, "output_tokens": 300},
            "measured_cost_usd": 0.42,
            "estimated_cost_usd": None,
            "provider_authorization": True,
            "provider_fixture": True,
        },
        "analysis": {"model": "deepseek-test"},
        "analysis_mode": {"v2": {"execution_status": "completed"}},
    },
    "external_live": {
        "ai": {
            "provider_state": "external_confirmed",
            "external_provider_responses": None,
            "live_requests": 7,
            "visual_findings": 0,
            "ocr_assisted_findings": 0,
            "model_observations": 0,
        },
    },
    "refused": {
        "ai": {
            "provider_state": "attempted_refused_locally",
            "local_refused_provider_responses": 2,
            "visual_findings": 0,
            "ocr_assisted_findings": 1,
            "model_observations": 3,
            "provider_fixture": True,
        },
    },
    "scripted": {
        "ai": {
            "provider_state": "scripted_local",
            "scripted_provider_responses": 3,
            "visual_findings": 2,
            "ocr_assisted_findings": 0,
            "model_observations": 2,
        },
    },
    "configured": {
        "ai": {
            "provider_state": "configured_not_invoked",
            "external_provider_responses": None,
            "visual_findings": 0,
            "ocr_assisted_findings": 0,
            "model_observations": 0,
        },
    },
    "no_visual": {
        "ai": {
            "provider_state": "no_visual_pass",
            "visual_findings": 0,
            "ocr_assisted_findings": 0,
            "model_observations": 0,
        },
    },
    "unknown": {
        "ai": {
            "provider_state": "unknown",
            "visual_findings": 0,
            "ocr_assisted_findings": 0,
            "model_observations": 0,
        },
    },
    "offline_fixture": {
        "ai": {
            "provider_state": "offline_local",
            "visual_findings": 1,
            "ocr_assisted_findings": 1,
            "model_observations": 1,
            "provider_fixture": True,
        },
    },
}


def _ai_case(state: str):
    def run(locale: str = "is") -> dict[str, str]:
        from bim_engine import report_pdf as rp

        data = _ai_data(locale, **_AI_STATES[state])
        return _emit(lambda: _call(rp._ai_section, _RecordingWriter(), data, locale=locale))

    return run


# ---------------------------------------------------------------------------
# Input accountability
# ---------------------------------------------------------------------------
def _reconciliation(exceptions: int = 1) -> dict:
    rec = {
        "selected_occurrences": 12,
        "pdf_occurrences": 10,
        "unsupported_inputs": 1,
        "processed_inputs": 9,
        "failed_inputs": 1,
        "corrupted_unreadable_inputs": 1,
        "pending_inputs": 2,
        "deferred_inputs": 3,
        "discovered_pdf_pages": 40,
        "registered_pages": 38,
        "unique_evidence_pages": 30,
        "shared_evidence_page_reuses": 8,
        "duplicate_content_inputs": 2,
        "pages_limited_or_unreadable": 1,
        "individual_limitation_events": 4,
        "work_disposition": {
            "runnable_pending_tasks": 5,
            "active_tasks": 1,
            "terminal_task_failures": 2,
            "uncertain_external_requests": 0,
            "mandatory_open_questions": 3,
            "advisory_open_questions": 6,
        },
    }
    files = [
        {
            "rel_path": f"file-{i}.pdf",
            "status": "failed",
            "disposition": "failed",
            "page_count": i,
            "reason": "read error",
        }
        for i in range(exceptions)
    ]
    files.append(
        {
            "rel_path": "ok.pdf",
            "status": "extracted",
            "disposition": "processed",
            "pages_discovered": 2,
        }
    )
    return {"reconciliation": rec, "files": files}


def _input_case(exceptions: int | None):
    def run(locale: str = "is") -> dict[str, str]:
        from bim_engine import report_pdf as rp

        data = {
            "scope": {"locale": locale},
            "inventory": _reconciliation(exceptions) if exceptions is not None else {},
        }
        return _emit(
            lambda: _call(
                rp._input_accountability_section, _RecordingWriter(), data, locale=locale
            )
        )

    return run


# ---------------------------------------------------------------------------
# Management report
# ---------------------------------------------------------------------------
def _coverage() -> dict:
    return {
        "overall_status": "completed",
        "pages_total": 40,
        "pages_evaluated": 40,
        "identity_coverage": {
            "resolved_pages": 30,
            "ambiguous_pages": 6,
            "unresolved_pages": 4,
        },
        "extraction": {"extracted": 40, "alternative_required": 5},
        "engineering_evidence": {
            "annotations_total": 120,
            "annotations_supported": 90,
            "annotations_ambiguous": 10,
            "annotations_observed": 12,
            "annotations_refused": 5,
            "annotations_partial": 3,
            "qualified_geometric_spans": 20,
            "pages_with_qualified_geometric_span": 8,
            "qualified_semantic_subjects": 15,
            "annotations_geometry_first_applied": 4,
            "annotations_scale_contradicted": 2,
        },
        "ocr_required_pages": 6,
        "ocr_completed_pages": 5,
        "measurement_subject_coverage": {
            "subject_class_counts": {"grid_axis_span": 7, "feature_span": 3},
            "withheld_observations": 4,
            "withheld_by_reason": {
                "annotation_geometry_selection_value_dependent": 2
            },
        },
        "ocr_engineering_evidence": {
            "annotations_total": 12,
            "annotations_current": 9,
            "annotations_stale": 3,
            "geometry_corroborated": 6,
            "comparison_admitted": 4,
        },
        "ocr_documentary_coverage": {
            "candidates_total": 8,
            "pages_with_candidates": 3,
            "corroborated_total": 5,
            "not_present_total": 3,
        },
        "ocr_documentary_qualification": {
            "qualified_total": 2,
            "qualified_observations": 4,
        },
        "dimension_chain_coverage": {
            "qualified_chains": 5,
            "pages_applicable": 9,
            "consistent_exact": 3,
            "consistent_within_rounding": 1,
            "arithmetic_disagreements": 1,
            "raster_qualified_chains": 2,
        },
        "foundation_pad_coverage": {
            "type_definitions": 4,
            "occurrences": 11,
            "completed_checks": 9,
            "consistent": 8,
            "inconsistent": 1,
            "status": "completed",
        },
        "opening_schedule_coverage": {
            "schedule_pages": 2,
            "types_defined": 6,
            "completed_checks": 10,
            "consistent": 8,
            "inconsistent": 2,
            "status": "completed",
        },
        "opening_property_coverage": {
            "observations": 12,
            "schedule_pages": 2,
            "hole_pages": 3,
            "completed_checks": 7,
            "distinct_claims": 4,
            "consistent": 5,
            "inconsistent": 2,
            "incompatible_basis_pairs": 2,
            "incompatible_basis_claims": 1,
            "status": "completed",
        },
        "level_consistency_coverage": {
            "pages_with_level_sets": 6,
            "completed_checks": 8,
            "consistent": 7,
            "inconsistent": 1,
        },
        "limitations": [
            "Fyrsta takmörkun.",
            "Önnur takmörkun.",
            "Þriðja takmörkun.",
            "Fjórða takmörkun.",
            "Fimmta takmörkun.",
            "Sjötta takmörkun.",
            "Sjöunda takmörkun er ekki sýnd.",
        ],
    }


def _comparison(index: int, state: str, **over) -> dict:
    item = {
        "finding_id": index,
        "comparison_state": state,
        "element_identifier": f"Element {index}",
        "direction": "global",
        "comparison_type": "numeric_measurement",
        "source_evidence": {"element_identifier": f"Element {index}"},
        "source_side": {"drawing_identifier": "A-101", "page_index": 0},
        "target_side": {"drawing_identifier": "A-102", "page_index": 1},
        "scope": "type_level",
        "machine_stale": False,
    }
    item.update(over)
    return item


def _comparisons(**over) -> dict:
    items = [
        _comparison(1, "comparable_equal"),
        _comparison(2, "comparable_different"),
        _comparison(3, "not_comparable"),
        _comparison(4, "unresolved"),
        _comparison(5, "incomplete_or_failed"),
    ]
    data = {
        "items": items,
        "current_count": len(items),
        "stale_count": 2,
        "distinct_current_claims": 3,
        "by_current_state": {
            "comparable_equal": 1,
            "comparable_different": 1,
            "conflicting_source_observations": 0,
            "source_conflict": 0,
            "not_comparable": 1,
            "unresolved": 1,
            "incomplete_or_failed": 1,
        },
        "by_current_scope": {"type_level": 2},
    }
    data.update(over)
    return data


def _finding(index: int, group: str, **over) -> dict:
    item = {
        "finding_id": index,
        "kind": "phase3_finding",
        "group": group,
        "review_status": group,
        "machine_stale": group == "stale",
        "summary_is": f"Samantekt {index}",
        "summary_en": f"Summary {index}",
        "title_is": f"Titill {index}",
        "title_en": f"Title {index}",
        "category": "conflicting_dimension",
    }
    item.update(over)
    return item


def _review() -> dict:
    return {
        "available": True,
        "counts": {
            "supplied_drawings": 4,
            "evaluated_reference_records": 9,
            "review_groups": 2,
            "references_needing_review": 5,
            "distinct_targets_not_supplied": 2,
            "not_supplied_location_count": 3,
            "not_supplied_source_drawing_count": 2,
            "referenced_identifier_variant_supplied": 0,
            "ambiguous_reference_records": 1,
            "target_view_not_located_records": 1,
            "source_view_unresolved_records": 0,
            "accounted_reference_records": 9,
        },
        "categories": [
            {
                "category": "missing_target",
                "title_is": "Vantar mark",
                "title_en": "Missing target",
                "group_count": 2,
                "occurrence_count": 3,
                "source_drawing_count": 2,
            }
        ],
        "groups": [],
    }


def _management_data(locale: str = "is", **over) -> dict:
    data = {
        "scope": {"locale": locale},
        "locale": locale,
        "project": {
            "name": "Project A",
            "number": "10001",
            "discipline": "Structural",
        },
        "run": {"run_id": "run-1", "status": "completed"},
        "run_detail": {
            "completed_at": "2026-01-01T00:00:00+00:00",
            "engine_version": "0.10.1",
        },
        "drawing_set": {"file_count": 3, "page_count": 40},
        "comparisons": _comparisons(),
        "drawing_set_review": _review(),
        "ai": {"provider_state": "offline_local"},
        "analysis_coverage": _coverage(),
        "native_dimension_comparison": {
            "grid_correspondence_pairs_admitted": 6,
            "grid_correspondence_systems_confirmed": 2,
            "grid_correspondence_value_independent_systems_confirmed": 1,
            "grid_correspondence_different_comparisons": 1,
            "project_property_pairs_admitted": 4,
            "project_property_different_comparisons": 1,
            "project_property_identity_conflicts": 1,
        },
        "included": [
            _finding(1, "unreviewed"),
            _finding(2, "investigation"),
            _finding(3, "confirmed"),
            _finding(4, "rejected"),
            _finding(5, "stale"),
            _finding(
                6,
                "unreviewed",
                chain_member={"member_text": "1200", "overall_text": "3000"},
            ),
            _finding(
                7,
                "unreviewed",
                cross_view={"direction": "not_applicable", "consistent": True},
            ),
        ],
        "limitations": [
            "Fyrsta takmörkun skýrslunnar.",
            "Önnur takmörkun skýrslunnar.",
        ],
        "source_freshness": {"stale": True},
        "finding_issue_groups": [],
        "issue_group_by_key": {},
    }
    data.update(over)
    return data


_MANAGEMENT_VARIANTS = {
    "full": {},
    "no_coverage": {"analysis_coverage": {}, "source_freshness": {}},
    "no_review": {"drawing_set_review": {"available": False}},
    "no_comparisons": {
        "comparisons": {
            "items": [],
            "current_count": 0,
            "stale_count": 0,
            "by_current_state": {},
        }
    },
    "stale_only": {
        "comparisons": {
            "items": [],
            "current_count": 0,
            "stale_count": 3,
            "by_current_state": {},
        }
    },
    "v2_failed": {
        "analysis_mode": {
            "v2": {
                "execution_status": "failed",
                "failure_reason": "provider timeout",
                "unresolved_mandatory": 2,
                "running_tasks": 0,
                "pending_tasks": 4,
                "failed_tasks": 1,
            }
        }
    },
    "v2_paused": {
        "analysis_mode": {
            "v2": {
                "execution_status": "paused",
                "unresolved_mandatory": 0,
                "running_tasks": 1,
                "pending_tasks": 2,
                "failed_tasks": 0,
            }
        }
    },
    "grid_plain": {
        "native_dimension_comparison": {
            "grid_correspondence_pairs_admitted": 4,
            "grid_correspondence_systems_confirmed": 2,
            "grid_correspondence_value_independent_systems_confirmed": 0,
            "grid_correspondence_different_comparisons": 0,
            "project_property_pairs_admitted": 0,
            "project_property_different_comparisons": 0,
            "project_property_identity_conflicts": 0,
        }
    },
    "no_native": {"native_dimension_comparison": {}},
    "chain_overflow": {
        "included": [
            _finding(
                20 + i,
                "unreviewed",
                chain_member={"member_text": str(1200 + i), "overall_text": "3000"},
            )
            for i in range(12)
        ]
    },
    "cross_overflow": {
        "included": [
            _finding(
                40 + i,
                "unreviewed",
                cross_view={"direction": "not_applicable", "consistent": True},
            )
            for i in range(14)
        ]
    },
    "subject_overflow": {
        "comparisons": {
            "items": [
                _comparison(i, "comparable_equal", element_identifier=f"Element {i}")
                for i in range(1, 23)
            ],
            "current_count": 22,
            "stale_count": 0,
            "by_current_state": {"comparable_equal": 22},
            "by_current_scope": {"type_level": 22},
        }
    },
    "unclassified_subjects": {
        "comparisons": {
            "items": [
                _comparison(1, "weird_state"),
                _comparison(2, "evaluation_error"),
            ],
            "current_count": 2,
            "stale_count": 1,
            "by_current_state": {"weird_state": 1, "evaluation_error": 1},
        }
    },
    "examples": {},
    "unknown_category": {
        "drawing_set_review": {
            **_review(),
            "categories": [
                {
                    "category": "future_category",
                    "group_count": 1,
                    "occurrence_count": 1,
                    "source_drawing_count": 1,
                }
            ],
        }
    },
}


def _management_case(variant: str):
    def run(locale: str = "is") -> dict[str, str]:
        from bim_engine import report_pdf as rp

        data = _management_data(locale, **_MANAGEMENT_VARIANTS[variant])
        options = _options(locale, scope="all", include_evidence=True)
        renderer = _StubRenderer() if variant == "examples" else None
        return _emit(
            lambda: rp._management_body(
                _RecordingWriter(), data, options, renderer, _Fonts()
            )
        )

    return run


# ---------------------------------------------------------------------------
# Footer / report chrome
# ---------------------------------------------------------------------------
def _finish_case(kind: str, template: str = "default"):
    def run(locale: str = "is") -> dict[str, str]:
        from bim_engine import report_pdf as rp

        data = {
            "scope": {"locale": locale},
            "locale": locale,
            "project": {"name": "Project A", "number": "10001"},
            "run_id": "run-1",
        }
        options = _options(locale, report_kind=kind, template=template)
        writer = _RecordingWriter(template=template)
        return _emit(
            lambda: rp._finish_report(
                writer, data, options, FINISH_DATE, "02", kind
            )
        )

    return run


CASES = {
    "ai_external_full": _ai_case("external_full"),
    "ai_external_live": _ai_case("external_live"),
    "ai_refused": _ai_case("refused"),
    "ai_scripted": _ai_case("scripted"),
    "ai_configured": _ai_case("configured"),
    "ai_no_visual": _ai_case("no_visual"),
    "ai_unknown": _ai_case("unknown"),
    "ai_offline_fixture": _ai_case("offline_fixture"),
    "input_accountability": _input_case(3),
    "input_accountability_overflow": _input_case(45),
    "input_accountability_empty": _input_case(None),
    "management_full": _management_case("full"),
    "management_no_coverage": _management_case("no_coverage"),
    "management_no_review": _management_case("no_review"),
    "management_no_comparisons": _management_case("no_comparisons"),
    "management_stale_only": _management_case("stale_only"),
    "management_v2_failed": _management_case("v2_failed"),
    "management_v2_paused": _management_case("v2_paused"),
    "management_grid_plain": _management_case("grid_plain"),
    "management_no_native": _management_case("no_native"),
    "management_chain_overflow": _management_case("chain_overflow"),
    "management_cross_overflow": _management_case("cross_overflow"),
    "management_subject_overflow": _management_case("subject_overflow"),
    "management_unclassified_subjects": _management_case("unclassified_subjects"),
    "management_examples": _management_case("examples"),
    "management_unknown_category": _management_case("unknown_category"),
    "finish_detailed": _finish_case("detailed"),
    "finish_management": _finish_case("management"),
    "finish_verkis": _finish_case("detailed", "verkis"),
    "finish_verkis_named": _finish_case("management", "verkis"),
}
NAMES = tuple(CASES)


def run_case(name: str, locale: str = "is") -> dict[str, str]:
    return CASES[name](locale)
