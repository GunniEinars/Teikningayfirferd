"""V2 finding-materialisation title and scope text (EV-15B-1c).

Only text *built by this module* is catalogued. The rest of a candidate payload is
synthesised or provider text and is stored as received (no template).
"""
from __future__ import annotations

from .core import define

V2M_TITLE_FALLBACK = define(
    "v2m.title.fallback",
    is_="Mögulegt ósamræmi í málsetningu",
    en="Possible inconsistency in a dimension",
)

V2M_TITLE_DETERMINISTIC = define(
    "v2m.title.deterministic",
    is_="Mögulegt ósamræmi í málsetningu milli teikninga (gerðarstig)",
    en="Possible inconsistency in a dimension between drawings (type level)",
)

# Appended to a candidate uncertainty that does not already state the type-level scope.
V2M_SCOPE_SENTENCE = define(
    "v2m.scope_sentence",
    is_=(
        "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu; hann staðfestir "
        "ekki hönnunarvillu og er aðeins vísbending sem þarf verkfræðilega yfirferð."
    ),
    en=(
        "The comparison is of a defined type, not an individual unit; it does not "
        "confirm a design defect and is only an indication that requires engineering "
        "review."
    ),
)
