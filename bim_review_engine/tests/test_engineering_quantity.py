"""CR16 — unified engineering quantity model (metric-first, imperial-capable).

These are unit proofs for the parser only. They do not assert real-world
detection rates; the production-shaped evaluation is a separate report.
"""

from __future__ import annotations

from fractions import Fraction

from bim_engine.engineering_quantity import (
    AUTHORITY_BARE_NUMBER,
    AUTHORITY_EXPLICIT_IMPERIAL,
    AUTHORITY_EXPLICIT_METRIC_UNIT,
    KIND_DIAMETER,
    KIND_NOMINAL_DESIGNATION,
    KIND_SCALE_OR_RATIO,
    KIND_SLOPE,
    ENGINEERING_QUANTITY_VERSION,
    classify_quantity,
    normalize_to_mm,
    parse_linear_quantity,
)


def test_version_present():
    assert ENGINEERING_QUANTITY_VERSION == "1.0.0"


# --- metric ----------------------------------------------------------------


def test_bare_integer_is_length_without_asserted_unit():
    q = parse_linear_quantity("2400")
    assert q is not None
    assert q.unit is None
    assert q.unit_authority == AUTHORITY_BARE_NUMBER
    assert q.normalized_mm == 2400.0
    assert q.exact_mm == Fraction(2400)


def test_metric_mm_suffix():
    q = parse_linear_quantity("2400 mm")
    assert q is not None
    assert q.unit == "mm"
    assert q.unit_authority == AUTHORITY_EXPLICIT_METRIC_UNIT
    assert q.normalized_mm == 2400.0


def test_metric_cm_suffix():
    q = parse_linear_quantity("240 cm")
    assert q is not None
    assert q.unit == "cm"
    assert q.normalized_mm == 2400.0
    assert q.exact_mm == Fraction(2400)


def test_metric_metres_icelandic_decimal_comma():
    q = parse_linear_quantity("2,40 m")
    assert q is not None
    assert q.unit == "m"
    assert q.exact_mm == Fraction(2400)
    assert q.normalized_mm == 2400.0
    assert q.precision == 2


def test_metric_metres_dot_decimal():
    q = parse_linear_quantity("2.40 m")
    assert q is not None
    assert q.exact_mm == Fraction(2400)


def test_metric_space_grouped_mm():
    q = parse_linear_quantity("2 400 mm")
    assert q is not None
    assert q.exact_mm == Fraction(2400)


def test_metric_precision_preserved():
    q = parse_linear_quantity("2400 mm")
    assert q is not None
    assert q.precision == 0
    q2 = parse_linear_quantity("2,5 cm")
    assert q2 is not None
    assert q2.exact_mm == Fraction(25)


# --- imperial --------------------------------------------------------------


def test_imperial_feet_inches_dash():
    q = parse_linear_quantity("5'-6\"")
    assert q is not None
    assert q.unit == "ft"
    assert q.unit_authority == AUTHORITY_EXPLICIT_IMPERIAL
    assert q.exact_mm == Fraction(16764, 10)  # 1676.4
    assert q.normalized_mm == 1676.4


def test_imperial_feet_inches_spaced_dash():
    q = parse_linear_quantity("5' - 6\"")
    assert q is not None
    assert q.exact_mm == Fraction(16764, 10)


def test_imperial_inches_fraction():
    q = parse_linear_quantity("3 1/2\"")
    assert q is not None
    assert q.unit == "in"
    assert q.exact_mm == Fraction(889, 10)  # 88.9


def test_imperial_mixed_feet_fractional_inches():
    q = parse_linear_quantity("2'-10 1/2\"")
    assert q is not None
    assert q.exact_mm == Fraction(8763, 10)  # 876.3


def test_imperial_large_mixed():
    q = parse_linear_quantity("20' - 2 3/8\"")
    assert q is not None
    # 20*304.8 + 2.375*25.4 = 6096 + 60.325 = 6156.325
    assert q.exact_mm == Fraction(6156325, 1000)


def test_imperial_zero_feet():
    q = parse_linear_quantity("0'-8\"")
    assert q is not None
    assert q.exact_mm == Fraction(2032, 10)


def test_imperial_feet_only():
    q = parse_linear_quantity("8'")
    assert q is not None
    assert q.exact_mm == Fraction(24384, 10)


def test_imperial_inches_only():
    q = parse_linear_quantity("6\"")
    assert q is not None
    assert q.unit == "in"
    assert q.exact_mm == Fraction(1524, 10)


def test_imperial_typographic_primes():
    q = parse_linear_quantity("9\u2032 - 0\u2033")
    assert q is not None
    assert q.exact_mm == Fraction(27432, 10)


def test_imperial_eighth_inch_exact():
    q = parse_linear_quantity("1/8\"")
    assert q is not None
    assert q.exact_mm == Fraction(127, 40)  # 3.175


# --- refusals --------------------------------------------------------------


def test_nominal_pipe_designation_is_not_length():
    assert parse_linear_quantity("DN100") is None
    refused = classify_quantity("DN100")
    assert refused is not None
    assert refused.quantity_kind == KIND_NOMINAL_DESIGNATION


def test_diameter_notation_is_not_length():
    assert parse_linear_quantity("\u00d8110") is None
    refused = classify_quantity("\u00d8110")
    assert refused is not None
    assert refused.quantity_kind == KIND_DIAMETER


def test_slope_is_not_length():
    assert parse_linear_quantity('8" / 12"') is None
    refused = classify_quantity('8" / 12"')
    assert refused is not None
    assert refused.quantity_kind == KIND_SLOPE


def test_scale_ratio_is_not_length():
    assert parse_linear_quantity("1:50") is None
    refused = classify_quantity("1:50")
    assert refused is not None
    assert refused.quantity_kind == KIND_SCALE_OR_RATIO


def test_imperial_scale_label_is_not_length():
    assert parse_linear_quantity("1/2\" = 1'-0\"") is None


def test_angle_is_not_length():
    assert parse_linear_quantity("90\u00b0") is None


def test_area_is_not_length():
    assert parse_linear_quantity("50 m2") is None


def test_component_designation_is_not_length():
    assert parse_linear_quantity("2x6") is None


def test_elevation_datum_is_not_length():
    assert parse_linear_quantity("+41.000") is None
    assert parse_linear_quantity("K=54,78") is None


def test_negative_imperial_datum_is_not_length():
    assert parse_linear_quantity("-0' - 1 1/2\"") is None


def test_date_is_not_length():
    assert parse_linear_quantity("04/13/2026") is None


def test_boilerplate_with_inches_is_not_length():
    assert parse_linear_quantity('2x6 STUDS @ 16"o.c.') is None


def test_drawing_identifier_is_not_length():
    assert parse_linear_quantity("C50.003") is None


def test_single_digit_is_not_a_candidate():
    # The historical candidate gate required 2-5 digits; this parser preserves it.
    assert parse_linear_quantity("1") is None


def test_six_digit_bare_number_is_not_a_candidate():
    assert parse_linear_quantity("123456") is None


def test_non_numeric_text():
    assert parse_linear_quantity("TYP.") is None
    assert parse_linear_quantity("") is None
    assert parse_linear_quantity(None) is None


# --- exactness and evidence ------------------------------------------------


def test_normalize_to_mm_helper():
    assert normalize_to_mm(parse_linear_quantity("240 cm")) == 2400.0
    assert normalize_to_mm(None) is None


def test_evidence_preserves_original_text_and_unit():
    q = parse_linear_quantity("2,40 m")
    assert q is not None
    evidence = q.to_evidence()
    assert evidence["raw_text"] == "2,40 m"
    assert evidence["original_unit"] == "m"
    assert evidence["quantity_kind"] == "linear_length"
    assert evidence["conversion_applied"] is True


def test_imperial_exactness_is_not_rounded_to_whole_mm():
    q = parse_linear_quantity("2'-10 1/2\"")
    assert q is not None
    # 876.3 mm is not an integer; it must survive exactly.
    assert q.exact_mm != Fraction(876)
    assert q.normalized_mm == 876.3
