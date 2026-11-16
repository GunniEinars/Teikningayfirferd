"""Drawing-evidence labels and visual assessment labels (EV-15B-2).

These strings travel in the read-only evidence contract and in the visual report
projection; they are never persisted. The Icelandic templates are copied
character for character from the former dictionaries. The assessment labels are
advisory machine judgements and keep every caution of the Icelandic text.
"""
from __future__ import annotations

from .core import define

# -- reference resolution labels (drawing_evidence) -------------------------
RESOLVED = define(
    "ev.resolution.resolved",
    is_="Leyst í markteikningu í safninu",
    en="Resolved to a target drawing in the collection",
)
SELF = define(
    "ev.resolution.self",
    is_="Vísar á sama blað (sjálfvísun)",
    en="Refers to the same sheet (self-reference)",
)
MISSING = define(
    "ev.resolution.missing",
    is_="Markteikning vantar í safnið",
    en="Target drawing is missing from the collection",
)
AMBIGUOUS = define(
    "ev.resolution.ambiguous",
    is_="Tvíræð tilvísun; engin ein markteikning",
    en="Ambiguous reference; no single target drawing",
)
MALFORMED = define(
    "ev.resolution.malformed",
    is_="Stytt/ógilt auðkenning; ekki hægt að leysa",
    en="Truncated/invalid identifier; cannot be resolved",
)
FOREIGN = define(
    "ev.resolution.foreign",
    is_="Verkefnanúmer passar ekki (hugsanleg prentvilla)",
    en="Project number does not match (possible printing error)",
)
UNRESOLVED = define(
    "ev.resolution.unresolved",
    is_="Tilvísun er óleyst",
    en="Reference is unresolved",
)

# -- reference context notes (drawing_evidence) ----------------------------
NOTE_RESOLVED = define(
    "ev.note.resolved",
    is_=(
        "Tilvísaða markteikningin er til og má opna sem samhengi. Engar "
        "staðsetningarsönnunargögn eru skráð á markteikningunni sjálfri."
    ),
    en=(
        "The referenced target drawing exists and can be opened as context. No "
        "location evidence is recorded on the target drawing itself."
    ),
)
NOTE_MISSING = define(
    "ev.note.missing",
    is_=(
        "Tilvísaða markteikningin er ekki í safninu; ekkert markteikningar-PDF er til."
    ),
    en=(
        "The referenced target drawing is not in the collection; no target "
        "drawing PDF exists."
    ),
)
NOTE_AMBIGUOUS = define(
    "ev.note.ambiguous",
    is_=(
        "Tilvísunin leysist í fleiri en eina teikningu; ekki er hægt að velja eitt markteikningar-PDF."
    ),
    en=(
        "The reference resolves to more than one drawing; a single target "
        "drawing PDF cannot be selected."
    ),
)
NOTE_MALFORMED = define(
    "ev.note.malformed",
    is_=("Auðkennið er stytt eða ógilt; engin markteikning er leyst."),
    en=("The identifier is truncated or invalid; no target drawing was resolved."),
)
NOTE_FOREIGN = define(
    "ev.note.foreign",
    is_=(
        "Verkefnanúmer auðkennisins passar ekki við safnið; hugsanleg prentvilla, engin markteikning leyst."
    ),
    en=(
        "The identifier's project number does not match the collection; "
        "possible printing error, no target drawing resolved."
    ),
)
NOTE_SELF = define(
    "ev.note.self",
    is_=(
        "Tilvísunin vísar á sama blað og heimildin; hún er ekki sjálfstæð markteikning."
    ),
    en=(
        "The reference points to the same sheet as the source; it is not an "
        "independent target drawing."
    ),
)
NOTE_UNRESOLVED = define(
    "ev.note.unresolved",
    is_=("Tilvísunin er óleyst; ekkert markteikningar-PDF er til."),
    en=("The reference is unresolved; no target drawing PDF exists."),
)
NOTE_TARGET_EXISTS = define(
    "ev.note.target_exists",
    is_=(
        "Tengd markteikning er til sem samhengi; engar staðsetningarsönnunargögn "
        "eru skráð á markteikningunni."
    ),
    en=(
        "The linked target drawing exists as context; no location evidence is "
        "recorded on the target drawing."
    ),
)

# -- visual assessment labels (visual_reporting) ---------------------------
ASSESS_CORROBORATED = define(
    "ev.assessment.corroborated",
    is_="Sjónræn sönnun styður ósamræmi (vélrænt mat).",
    en="Visual evidence supports an inconsistency (machine assessment).",
)
ASSESS_PLAUSIBLE = define(
    "ev.assessment.plausible",
    is_="Mögulegt ósamræmi sem þarf verkfræðilega yfirferð.",
    en="Possible inconsistency that requires engineering review.",
)
ASSESS_LEGITIMATE = define(
    "ev.assessment.legitimate",
    is_="Ekki stutt ósamræmi; líklega réttmæt teiknivenja.",
    en="Unsupported inconsistency; probably a legitimate drawing convention.",
)
ASSESS_INSUFFICIENT = define(
    "ev.assessment.insufficient",
    is_="Ófullnægjandi sjónrænar heimildir til að meta.",
    en="Insufficient visual evidence to assess.",
)
ASSESS_UNABLE = define(
    "ev.assessment.unable",
    is_="Ekki var hægt að meta með sjónrænni greiningu.",
    en="Could not be assessed by visual analysis.",
)
