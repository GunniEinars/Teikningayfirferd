"""Review-contract notes and computed labels (EV-15B-2).

Every text here is computed when the contract is read. It is never persisted, so
it renders in the ``locale`` of the contract build. The Icelandic templates are
copied character for character from the former strings; the English templates
kept every source-freshness warning, verification limit and coverage caveat of
their Icelandic source.

Notes that were already written in English before this slice are NOT converted:
their Icelandic-mode bytes are part of the frozen output and they already read
correctly in English.
"""
from __future__ import annotations

from .core import define

# -- local VLM status projection --------------------------------------------
LOCAL_VLM_NOT_RUN = define(
    "ct.local_vlm.not_run",
    is_="Staðbundin myndgervigreind var ekki keyrð í þessari yfirferð.",
    en="Local image AI was not run in this review.",
)

# -- source freshness limitations -------------------------------------------
SOURCE_ROOT_UNAVAILABLE = define(
    "ct.source.root_unavailable",
    is_=(
        "Upprunamappa greiningarinnar er ekki aðgengileg; ekki er hægt að "
        "sannreyna að skrárnar séu óbreyttar. Niðurstöður eru ekki merktar "
        "úreltar eingöngu vegna þessa, en núverandi staðfesting er felld niður."
    ),
    en=(
        "The analysis source folder is not accessible; it cannot be verified "
        "that the files are unchanged. Results are not marked stale for that "
        "reason alone, but the current confirmation is withheld."
    ),
)
SOURCE_CHANGED = define(
    "ct.source.changed",
    is_=(
        "{n} upprunateikning(ar) hafa breyst á diski eftir greiningu; "
        "núverandi niðurstöður úr þeim eru ekki staðfestar fyrir breytta skrá."
    ),
    en=(
        "{n} source drawing(s) have changed on disk after the analysis; current "
        "results from them are not confirmed for the changed file."
    ),
)
SOURCE_MISSING = define(
    "ct.source.missing",
    is_=(
        "{n} upprunateikning(ar) sem greiningin byggir á hafa horfið "
        "eða eru ekki aðgengilegar."
    ),
    en=(
        "{n} source drawing(s) that the analysis relies on have disappeared or "
        "are not accessible."
    ),
)
SOURCE_UNREADABLE = define(
    "ct.source.unreadable",
    is_="{n} upprunateikning(ar) eru ekki læsilegar í núverandi stöðu.",
    en="{n} source drawing(s) are not readable in their current state.",
)
SOURCE_MISSING_HASH = define(
    "ct.source.missing_hash",
    is_=(
        "{n} upprunaskrá(r) hafa ekki vistað efnisþekkt; ekki "
        "er hægt að sannreyna að þær séu óbreyttar."
    ),
    en=(
        "{n} source file(s) have no stored content hash; it cannot be verified "
        "that they are unchanged."
    ),
)
SOURCE_UNVERIFIED = define(
    "ct.source.unverified",
    is_=(
        "{n} upprunaskrá(r) er ekki hægt að sannreyna í "
        "núverandi stöðu; núverandi staðfesting er felld niður."
    ),
    en=(
        "{n} source file(s) cannot be verified in their current state; the "
        "current confirmation is withheld."
    ),
)

# -- source freshness warnings and coverage limitations ---------------------
SOURCE_STALE_WARNING = define(
    "ct.source.stale_warning",
    is_=(
        "VIÐVÖRUN: Upprunateikningar hafa breyst, horfið eða eru ekki læsilegar "
        "eftir að greiningin var gerð. Niðurstöður sem byggja á þeim eru ekki "
        "staðfestar fyrir núverandi skrár og eru sýndar sem úreltar; "
        "mannleg yfirferð er varðveitt sem söguleg ákvörðun. Keyrðu nýja "
        "greiningu á breyttum skrám til að staðfesta núverandi niðurstöður."
    ),
    en=(
        "WARNING: The source drawings have changed, disappeared or become "
        "unreadable after the analysis was made. Results that rest on them are "
        "not confirmed for the current files and are shown as stale; the human "
        "review is preserved as a historical decision. Run a new analysis on "
        "the changed files to confirm the current results."
    ),
)
SOURCE_VERIFICATION_WARNING = define(
    "ct.source.verification_warning",
    is_=(
        "VIÐVÖRUN: Ekki tókst að sannreyna að upprunateikningar séu óbreyttar "
        "(t.d. vegna þess að upprunamappa er ekki aðgengileg). Núverandi "
        "vélræn staðfesting er felld niður þar til sannreyning tekst; þetta "
        "er ekki fullyrðing um að skrárnar hafi breyst. Mannleg yfirferð er "
        "varðveitt."
    ),
    en=(
        "WARNING: It could not be verified that the source drawings are "
        "unchanged (for example because the source folder is not accessible). "
        "The current machine confirmation is withheld until verification "
        "succeeds; this is not an assertion that the files have changed. The "
        "human review is preserved."
    ),
)
SOURCE_STALE_COVERAGE = define(
    "ct.source.stale_coverage",
    is_=(
        "Upprunateikningar hafa breyst eftir greiningu; verkfræðileg þekja "
        "núverandi skráa er ekki staðfest."
    ),
    en=(
        "The source drawings have changed after the analysis; the engineering "
        "coverage of the current files is not confirmed."
    ),
)
SOURCE_VERIFICATION_COVERAGE = define(
    "ct.source.verification_coverage",
    is_=(
        "Upprunateikningar eru ekki sannreynanlegar í núverandi stöðu; "
        "núverandi vélræn staðfesting er felld niður en gögnin eru ekki "
        "merkt sem breytt."
    ),
    en=(
        "The source drawings cannot be verified in their current state; the "
        "current machine confirmation is withheld, but the data are not marked "
        "as changed."
    ),
)

# -- adaptive analysis ------------------------------------------------------
ADAPTIVE_NO_PLAN = define(
    "ct.adaptive.no_plan",
    is_=(
        "Þessi keyrsla er eldri en aðlögunarstýringin: ekkert varðveitt "
        "aðlögunarplan er til. Það er ekki jákvæð staðfesting á því að allar "
        "viðeigandi athuganir hafi verið framkvæmdar."
    ),
    en=(
        "This run predates adaptive analysis control: no stored adaptive plan "
        "exists. That is not positive confirmation that all applicable checks "
        "were performed."
    ),
)
