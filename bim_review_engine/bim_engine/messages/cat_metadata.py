"""Project-metadata draft labels, warnings and local-OCR notes (EV-15B-2).

The new-project wizard shows these strings from the ``project-metadata`` draft.
They are computed on every call and never persisted. The Icelandic templates are
copied character for character from the former literals; the English templates
describe the same evidence and keep every "not requested / not available /
native text only" statement.
"""
from __future__ import annotations

from .core import define

# -- title-block field labels ----------------------------------------------
FIELD_PROJECT = define("pm.field.project", is_="Heiti verkefnis", en="Project name")
FIELD_PROJECT_NUMBER = define(
    "pm.field.project_number", is_="Verknúmer", en="Project number"
)
FIELD_DISCIPLINE = define("pm.field.discipline", is_="Fagsvið / AD", en="Discipline / AD")
FIELD_PROJECT_STAGE = define(
    "pm.field.project_stage", is_="Verkefnastig", en="Project stage"
)
FIELD_DRAWING_TYPE = define(
    "pm.field.drawing_type",
    is_="Tegund teikningar (fagsvið | svæði | tegund)",
    en="Drawing type (discipline | area | type)",
)
FIELD_COMPANY = define("pm.field.company", is_="Fyrirtæki", en="Company")
FIELD_DESIGNER = define("pm.field.designer", is_="Hönnuður", en="Designer")
FIELD_OWNER = define("pm.field.owner", is_="Eigandi", en="Owner")
FIELD_ISSUE = define("pm.field.issue", is_="Útgáfa", en="Issue")

FIELD_LABELS = {
    "project": FIELD_PROJECT,
    "project_number": FIELD_PROJECT_NUMBER,
    "discipline": FIELD_DISCIPLINE,
    "project_stage": FIELD_PROJECT_STAGE,
    "drawing_type": FIELD_DRAWING_TYPE,
    "company": FIELD_COMPANY,
    "designer": FIELD_DESIGNER,
    "owner": FIELD_OWNER,
    "issue": FIELD_ISSUE,
}

# -- local OCR accounting notes --------------------------------------------
OCR_NOT_REQUESTED = define(
    "pm.ocr.not_requested",
    is_="Staðbundið OCR var ekki beðið um.",
    en="Local OCR was not requested.",
)
OCR_UNAVAILABLE = define(
    "pm.ocr.unavailable",
    is_="Staðbundið OCR er ekki tiltækt; aðeins textalag PDFs var notað.",
    en="Local OCR is not available; only the PDF text layer was used.",
)
OCR_NOT_NEEDED = define(
    "pm.ocr.not_needed",
    is_="Ekkert þurfti staðbundið OCR; textalag PDFs nægði fyrir úrtakið.",
    en="No local OCR was needed; the PDF text layer sufficed for the sample.",
)
OCR_NO_VALUES = define(
    "pm.ocr.no_values",
    is_="Staðbundið OCR var keyrt en skilaði engum nothæfum titilreitsgildum.",
    en="Local OCR ran but returned no usable title-block values.",
)
OCR_ONLY_DRAWING_NUMBER = define(
    "pm.ocr.only_drawing_number",
    is_=(
        "Staðbundið OCR fann aðeins prentað teikninganúmer, ekki aðra "
        "nauðsynlega titilreitsreiti."
    ),
    en=(
        "Local OCR found only the printed drawing number, not the other "
        "required title-block fields."
    ),
)
OCR_FILLED = define(
    "pm.ocr.filled",
    is_=(
        "Staðbundið OCR las "
        "{pages} blaðsíðu(r) og fyllti "
        "{fields} reiti sem textalagið gaf ekki."
    ),
    en=(
        "Local OCR read {pages} page(s) and filled {fields} field(s) that the "
        "text layer did not provide."
    ),
)

# -- draft warnings --------------------------------------------------------
UNKNOWN_REASON = define("pm.unknown_reason", is_="óþekkt ástæða", en="unknown reason")
WARN_READ_FAILED = define(
    "pm.warn.read_failed",
    is_="gat ekki lesið {name}: {error}",
    en="could not read {name}: {error}",
)
WARN_FIELD_MISSING = define(
    "pm.warn.field_missing",
    is_="reitur „{label}“ fannst ekki í úrtakinu",
    en="field “{label}” was not found in the sample",
)
WARN_FIELD_CONFLICT = define(
    "pm.warn.field_conflict",
    is_="reitur „{label}“ er misvísandi: {value} vs {conflicts}",
    en="field “{label}” is contradictory: {value} vs {conflicts}",
)
WARN_OCR_UNAVAILABLE = define(
    "pm.warn.ocr_unavailable",
    is_=(
        "Staðbundið OCR er ekki tiltækt ("
        "{reason}"
        "); aðeins textalag PDFs var notað."
    ),
    en=(
        "Local OCR is not available ({reason}); only the PDF text layer was "
        "used."
    ),
)
WARN_OCR_NO_VALUES = define(
    "pm.warn.ocr_no_values",
    is_="Staðbundið OCR skilaði engum nothæfum titilreitsgildum í úrtakinu.",
    en="Local OCR returned no usable title-block values in the sample.",
)
