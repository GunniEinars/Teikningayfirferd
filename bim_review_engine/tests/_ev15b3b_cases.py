"""Deterministic branch cases for EV-15B-3b (PDF comparison text and report body).

Each case calls the real, un-converted producer with a hand-built mapping and
returns the Icelandic texts it emits. The golden captured BEFORE the conversion
proves that ``locale="is"`` still reproduces them byte for byte. No database, no
drawing, no network.

Cases are grouped by the function under test so a failing branch is named.
"""
from __future__ import annotations

from bim_engine.constants import DIM_BASIS_NATIVE_SPECIFICATION

EQUAL_REASON = (
    "deterministic comparison: the same element/property/direction resolves to "
    "equal values under a compatible unit basis (and datum basis where applicable)"
)
REFUSED_REASON = (
    "the readings share an element/property slot but the deterministic rule "
    "refused them (incompatible datum, unit or comparison semantics)"
)


def _base_item(**over) -> dict:
    item = {
        "comparison_state": "comparable_equal",
        "outcome": "equal_comparable",
        "evidence_authority": "verified_native",
        "comparison_type": "numeric_measurement",
        "element_identifier": "E-1",
        "property_name": "concrete_cover",
        "direction": "horizontal",
        "reason": EQUAL_REASON,
        "source_value_raw": "40 mm",
        "target_value_raw": "40 mm",
        "source_value_normalized": 40.0,
        "target_value_normalized": 40.0,
        "source_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "target_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "source_side": {"location": {"status": "exact", "point": {"x": 1.5, "y": 2.5}}},
        "target_side": {"location": {"status": "exact", "point": {"x": 3.5, "y": 4.5}}},
    }
    item.update(over)
    return item


_ITEMS = {
    "detail_equal_measurement": _base_item(),
    "detail_equal_identifier": _base_item(
        comparison_type="drawing_view_identifier",
        property_name="referenced_target",
        direction="none",
        source_value_raw="A-101",
        target_value_raw="A-101",
        source_value_normalized=None,
        target_value_normalized=None,
        source_evidence={"raw_value": "A-101"},
        target_evidence={"raw_value": "A-101"},
    ),
    "detail_different_measurement": _base_item(
        comparison_state="comparable_different",
        outcome="different_comparable",
        reason=REFUSED_REASON,
        target_value_raw="50 mm",
        target_value_normalized=50.0,
        target_evidence={"raw_value": "50 mm", "value": 50.0, "unit": "mm"},
    ),
    "detail_different_identifier": _base_item(
        comparison_state="comparable_different",
        outcome="different_comparable",
        comparison_type="drawing_view_identifier",
        property_name="referenced_target",
        direction="none",
        source_value_raw="A-101",
        target_value_raw="A-102",
        source_evidence={"raw_value": "A-101"},
        target_evidence={"raw_value": "A-102"},
    ),
    "detail_not_comparable": _base_item(
        comparison_state="not_comparable", outcome="not_comparable"
    ),
    "detail_unresolved_model": _base_item(
        comparison_state="model_verdict_conflicts_with_evidence",
        outcome="unresolved",
    ),
    "detail_incomplete": _base_item(
        comparison_state="incomplete_or_failed", outcome="evaluation_error"
    ),
    "detail_conflicting_source": _base_item(
        comparison_state="conflicting_source_observations",
        outcome="source_conflict",
    ),
    "detail_insufficient": _base_item(
        comparison_state="insufficient_evidence", outcome="insufficient_evidence"
    ),
    "detail_stale": _base_item(machine_stale=True, machine_stale_reason="source_content_changed"),
    "detail_stale_reason_fallback": _base_item(
        machine_stale=True, machine_stale_reason="", reason="source content changed"
    ),
    "detail_specification": _base_item(
        source_evidence={
            "basis": DIM_BASIS_NATIVE_SPECIFICATION,
            "raw_value": "40 mm",
            "value": 40.0,
            "unit": "mm",
        },
        target_evidence={
            "basis": DIM_BASIS_NATIVE_SPECIFICATION,
            "raw_value": "40 mm",
            "value": 40.0,
            "unit": "mm",
        },
    ),
    "detail_property_label": _base_item(
        element_identifier="",
        property_name="cross_section_width",
        comparison_type="",
    ),
    "detail_approximate": _base_item(approximate={"source": True}),
    "detail_direction_not_applicable": _base_item(direction="not_applicable"),
    "detail_unmapped_reason": _base_item(
        reason="a future engine explanation about source and target values"
    ),
    "detail_icelandic_reason": _base_item(reason="Skýring á íslensku"),
    "detail_no_evidence": {
        "comparison_state": "comparable_equal",
        "outcome": "",
        "evidence_authority": "",
        "element_identifier": "E-1",
        "property_name": "concrete_cover",
        "source_side": {},
        "target_side": {},
    },
    "detail_grid": _base_item(
        grid_correspondence={
            "axis_pair": ["B8", "B9"],
            "orientation": "H",
            "source": {"printed_value_mm": 7380, "grid_line_span_mm": 7379.5},
            "target": {"printed_value_mm": 5820, "grid_line_span_mm": None},
        }
    ),
    "detail_duplicate_authoritative": _base_item(
        duplicate_submission={
            "identity": {
                "page_structure_jaccard": 0.9876,
                "structural_floor": 0.8,
                "scale": "1:50",
            },
            "source": {"rel_path": "a.pdf", "page_index": 0, "submission_date": "2026-01-01"},
            "target": {"rel_path": "b.pdf", "page_index": 1, "submission_date": ""},
            "authoritative_drawing_number": True,
            "printed_sheet_identifier": "A-101",
        }
    ),
    "detail_duplicate_minimal": _base_item(
        duplicate_submission={
            "identity": {},
            "source": {},
            "target": {},
        }
    ),
}


def _pairs(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return dict(rp._cmp_detail_pairs(_ITEMS[name], locale))


# -- individual helpers -------------------------------------------------------
def _reading(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    anchor, stored_raw, stored_norm = _READINGS[name]
    return {"reading": rp._cmp_reading(anchor, stored_raw, stored_norm, locale)}


_READINGS = {
    "reading_unit": ({"raw_value": "40 mm", "value": 40.0, "unit": "mm"}, None, None),
    "reading_no_unit": ({"raw_value": "40", "value": 40.0}, None, None),
    "reading_label_raw": ({"observed_label": "about 40"}, None, None),
    "reading_stored_raw": ({}, "40 mm", 40.0),
    "reading_nested_normalized": (
        {"raw_value": "40 mm", "normalized_value": {"value": 40.0, "unit": "mm"}},
        None,
        None,
    ),
    "reading_stored_normalized": ({"raw_value": "40 mm"}, None, "40"),
    "reading_non_integer": ({"raw_value": "1.25 m", "value": 1250.5, "unit": "mm"}, None, None),
    "reading_empty": ({}, None, None),
}


def _side(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"label": rp._cmp_side_label(_SIDES[name], "source", locale)}


_SIDES = {
    "side_identifier": {"source_identifier": "A-101"},
    "side_page_uid": {"source_page_uid": "puid-1"},
    "side_unknown": {},
    "side_duplicate": {
        "duplicate_submission": {
            "source": {"rel_path": "a.pdf", "page_index": 0, "submission_date": "2026-01-01"}
        }
    },
    "side_duplicate_no_date": {
        "duplicate_submission": {"source": {"rel_path": "a.pdf", "page_index": 1}}
    },
    "side_duplicate_unknown_file": {
        "duplicate_submission": {"source": {"page_index": None}}
    },
}


def _duplicate(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"text": rp._cmp_duplicate_submission(_DUPLICATES[name], locale) or ""}


_DUPLICATES = {
    "duplicate_absent": {"element_identifier": "E-1"},
    "duplicate_full": {
        "duplicate_submission": {
            "identity": {
                "page_structure_jaccard": 0.9876,
                "structural_floor": 0.8,
                "scale": "1:50",
            },
            "source": {"submission_date": "2026-01-01"},
            "target": {"submission_date": "2026-02-02"},
            "authoritative_drawing_number": True,
            "printed_sheet_identifier": "A-101",
        }
    },
    "duplicate_no_jaccard": {
        "duplicate_submission": {
            "identity": {"scale": "1:50"},
            "source": {},
            "target": {},
        }
    },
    "duplicate_no_printed": {
        "duplicate_submission": {
            "identity": {},
            "source": {},
            "target": {},
        }
    },
}


def _grid(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"text": rp._cmp_grid_correspondence(_GRIDS[name], locale) or ""}


_GRIDS = {
    "grid_absent": {"element_identifier": "E-1"},
    "grid_full": {
        "grid_correspondence": {
            "axis_pair": ["B8", "B9"],
            "orientation": "H",
            "source": {"printed_value_mm": 7380, "grid_line_span_mm": 7379.5},
            "target": {"printed_value_mm": 5820, "grid_line_span_mm": None},
        }
    },
    "grid_minimal": {"grid_correspondence": {}},
    "grid_vertical": {
        "grid_correspondence": {
            "axis_pair": [],
            "orientation": "V",
            "source": {},
            "target": {},
        }
    },
    "grid_other_orientation": {
        "grid_correspondence": {"axis_pair": ["1", "2"], "orientation": "X"}
    },
}


def _location(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"text": rp._cmp_location(_LOCATIONS[name], "source", locale)}


_LOCATIONS = {
    "location_point": {
        "source_identifier": "A-101",
        "source_pdf_rel_path": "sub/a.pdf",
        "source_page_index": 0,
        "source_side": {"location": {"status": "exact", "point": {"x": 1.5, "y": 2.5}}},
    },
    "location_rect": {
        "source_page_uid": "puid-1",
        "source_page_index": None,
        "source_side": {
            "location": {"rect": {"x0": 1.0, "y0": 2.0, "x1": 3.0, "y1": 4.0}},
            "page_index": 4,
        },
    },
    "location_none": {
        "source_identifier": "A-101",
        "source_side": {"location": {"status": "sheet_only"}},
    },
    "location_no_page": {
        "source_identifier": "A-101",
        "source_side": {"location": {"status": "approximate", "point": {"x": 1.0, "y": 2.0}}},
    },
    "location_invalid_point": {
        "source_identifier": "A-101",
        "source_page_index": 0,
        "source_side": {"location": {"status": "exact", "point": {"x": "x"}}},
    },
    "location_unknown_status": {
        "source_identifier": "A-101",
        "source_page_index": 0,
        "source_side": {"location": {"status": "future_state"}},
    },
    "location_no_pdf": {
        "source_identifier": "A-101",
        "source_page_index": 0,
        "source_side": {},
    },
}


def _basis(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"text": rp._cmp_basis(_BASES[name], locale)}


_BASES = {
    "basis_full": {
        "basis": {"source": "measured", "target": "computed"},
        "unit_basis": {"source": "same_document"},
        "datum": {"source": "project:77031"},
    },
    "basis_missing": {},
    "basis_datum_none": {
        "source_evidence": {"basis": "explicit", "unit_basis": "sheet_scale"},
        "target_evidence": {},
        "datum": {"target": "-"},
    },
}


def _coverage(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"text": rp._coverage_page_text(_COVERAGE[name], locale)}


_COVERAGE = {
    "coverage_not_evaluated": {
        "overall_status": "not_evaluated",
        "pages_total": 12,
        "pages_evaluated": 0,
    },
    "coverage_normal": {
        "overall_status": "completed",
        "pages_total": 12,
        "pages_evaluated": 10,
    },
}


def _scope(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    options = rp.ReportOptions(scope="all", locale=locale)
    if name == "scope_confirmed":
        options = rp.ReportOptions(scope="confirmed", locale=locale)
    elif name == "scope_reviewed":
        options = rp.ReportOptions(scope="reviewed", locale=locale)
    elif name == "scope_reviewed_incl_stale":
        options = rp.ReportOptions(scope="reviewed_incl_stale", locale=locale)
    elif name == "scope_refined":
        options = rp.ReportOptions(
            scope="all",
            include_unreviewed=False,
            include_rejected=False,
            include_stale=False,
            locale=locale,
        )
    elif name == "scope_refined_stale":
        options = rp.ReportOptions(
            scope="reviewed", include_stale=True, locale=locale
        )
    return {"label": rp._scope_label(options)}


def _incl(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"value": rp._incl(name == "incl_yes", locale)}


_CASES = {}
for _name in _ITEMS:
    _CASES[_name] = _pairs
for _name in _READINGS:
    _CASES[_name] = _reading
for _name in _SIDES:
    _CASES[_name] = _side
for _name in _DUPLICATES:
    _CASES[_name] = _duplicate
for _name in _GRIDS:
    _CASES[_name] = _grid
for _name in _LOCATIONS:
    _CASES[_name] = _location
for _name in _BASES:
    _CASES[_name] = _basis
for _name in _COVERAGE:
    _CASES[_name] = _coverage
for _name in (
    "scope_confirmed",
    "scope_all",
    "scope_reviewed",
    "scope_reviewed_incl_stale",
    "scope_refined",
    "scope_refined_stale",
):
    _CASES[_name] = _scope
for _name in ("incl_yes", "incl_no"):
    _CASES[_name] = _incl

NAMES = tuple(sorted(_CASES))


def run_case(name: str, locale: str = "is") -> dict[str, str]:
    """Call one real producer; ``locale`` is honoured after the conversion."""
    if name not in _CASES:
        raise KeyError(name)
    return _CASES[name](name, locale)
