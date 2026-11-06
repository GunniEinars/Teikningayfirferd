"""GENERALIZATION-1 regression: opaque UUID file names are not identities.

Public drawing archives and document exports commonly name PDFs after a UUID.
Before this correction the adaptive identifier grammar admitted the UUID as a
"structured" drawing number. Every page of a multi-page PDF then carried the
same filename-derived identity, producing false ``R-E1`` duplicate-sheet and
``R-H1`` set-convention findings on perfectly ordinary modern drawing sets.

The correction is deliberately at the identifier-candidate layer: a UUID/GUID
token is never a drawing-number candidate. No comparison, title-block or
coverage semantics change.
"""

from bim_engine.drawing_identity import filename_identifier
from bim_engine.profiles import (
    DEFAULT,
    TEKLA_IS,
    filename_candidates,
    find_identifier_candidates,
)

UUIDS = [
    "7b826f5a-8c53-4240-beae-3cf152da164f",
    "7B826F5A-8C53-4240-BEAE-3CF152DA164F",
    "fdb3025b-51af-453a-899c-70c3c9b52cf3",
    "{7b826f5a-8c53-4240-beae-3cf152da164f}",
    "7b826f5a8c534240beae3cf152da164f",
]


def test_uuid_filenames_are_not_identifiers():
    for value in UUIDS:
        assert filename_identifier(f"{value}.pdf", DEFAULT) is None, value
        assert filename_candidates(f"{value}.pdf", DEFAULT) == [], value


def test_uuid_tokens_in_text_are_not_identifiers():
    for value in UUIDS:
        assert find_identifier_candidates(DEFAULT, value) == [], value
        assert (
            find_identifier_candidates(
                DEFAULT, f"Teikning {value} Dags. 12.05.2025"
            )
            == []
        ), value


def test_uuid_tokens_with_urn_prefix_are_not_identifiers():
    assert (
        filename_identifier(
            "urn:uuid:7b826f5a-8c53-4240-beae-3cf152da164f.pdf", DEFAULT
        )
        is None
    )


def test_real_drawing_identifiers_are_preserved():
    assert filename_identifier("A-101.pdf", DEFAULT) == "A-101"
    assert filename_identifier("S-201.pdf", DEFAULT) == "S-201"
    assert (
        filename_identifier("PRJ-2026-STR-DWG-1042.pdf", DEFAULT)
        == "PRJ-2026-STR-DWG-1042"
    )
    assert filename_identifier("C50.030.pdf", DEFAULT) == "C50.030"
    assert filename_identifier("LU-23022.pdf", DEFAULT) == "LU-23022"
    assert (
        filename_identifier("77031-TC-902-20000-1-00-A41.pdf", TEKLA_IS)
        == "77031-TC-902-20000-1-00-A41"
    )
