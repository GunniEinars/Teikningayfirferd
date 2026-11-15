"""Catalogue: persisted finding text of R-J6 level elevation consistency (EV-15B-1a).

Icelandic is the former f-string of ``bim_review_engine/level_consistency.py``
byte for byte. English keeps every limitation the Icelandic sentence states:
the levels are correlated by ascending rank, not by an independently identified
storey, and the difference is an advisory indication, not a confirmed error.
"""
from __future__ import annotations

from .core import define

LC_TITLE = define(
    "lc.title",
    is_="GK-hæðarkóti í samsvarandi röð innan hæðarsetts er ólíkur á tveimur teikningum",
    en="The GK elevation at the corresponding rank in a level set differs on two drawings",
)
LC_SUMMARY = define(
    "lc.summary",
    is_=(
        "Á teikningunni {source} er GK-hæðarkóti í röð {rank} af {levels} skráður "
        "{source_m:.3f} m, en á teikningunni {target} er hæðin í sömu röð "
        "{target_m:.3f} m. Munurinn er {difference:+.0f} mm."
    ),
    en=(
        "On the drawing {source} the GK elevation at rank {rank} of {levels} is "
        "recorded as {source_m:.3f} m, but on the drawing {target} the elevation "
        "at the same rank is {target_m:.3f} m. The difference is "
        "{difference:+.0f} mm."
    ),
)
LC_RANK_PAIR = define(
    "lc.rank_pair",
    is_="röð {rank}: {source_m:.3f} m = {target_m:.3f} m",
    en="rank {rank}: {source_m:.3f} m = {target_m:.3f} m",
)
LC_DETAIL = define(
    "lc.detail",
    is_=(
        "Báðar teikningar bera sama staðfesta verkefnisnúmer ({project}) og "
        "tilheyra sama teikningasafni/seríu (scope {series}). Þær bera {levels} "
        "aðskilda GK-gólfkóta. Hæðirnar eru paraðar eftir hækkandi röð innan "
        "settsins, ekki eftir nákvæmu tölugildi; þetta er töluleg röðunartenging, "
        "ekki sjálfstætt auðkennd hæð. Eftirfarandi hæðir samræmast innan "
        "{tolerance:.0f} mm vikmarks og staðfesta röðunina: {ranks}. Aðeins ein "
        "hæð í settinu víkur frá. Þetta er vélræn ábending um ósamræmi milli "
        "teikninga; ekki er fullyrt hvor hæðin er rétt, að um hönnunarvillu sé að "
        "ræða, að um útgáfuröð sé að ræða eða að um sama líkamlega ástand sé að "
        "ræða."
    ),
    en=(
        "Both drawings carry the same confirmed project number ({project}) and "
        "belong to the same drawing set/series (scope {series}). They carry "
        "{levels} distinct GK finished-floor levels. The elevations are paired by "
        "ascending rank within the set, not by an exact numeric value; this is a "
        "numeric rank correlation, not an independently identified storey. The "
        "following elevations agree within a {tolerance:.0f} mm tolerance and "
        "confirm the ranking: {ranks}. Only one elevation in the set deviates. "
        "This is a machine indication of a discrepancy between drawings; it is "
        "not claimed which elevation is correct, that a design error exists, "
        "that a revision order exists, or that the same physical state is "
        "involved."
    ),
)
LC_ACTION = define(
    "lc.action",
    is_=(
        "Berðu saman GK-hæðarkótana á báðum teikningunum og staðfestu hvort "
        "hæðin, röðin eða teikningin er rétt."
    ),
    en=(
        "Compare the GK elevations on both drawings and confirm whether the "
        "elevation, the rank or the drawing is correct."
    ),
)
LC_UNCERTAINTY = define(
    "lc.uncertainty",
    is_=(
        "Hæðir eru paraðar eftir röð innan settsins, ekki eftir nákvæmu "
        "tölugildi; röðunin er töluleg tenging, ekki sjálfstætt auðkennd hæð. Ef "
        "teikning sýnir aðra undirmengi hæða getur röðun ekki staðist og þá er "
        "ekki borið saman. Mismunur er rannsóknaratriði, ekki staðfest villa."
    ),
    en=(
        "Elevations are paired by rank within the set, not by an exact numeric "
        "value; the ranking is a numeric correlation, not an independently "
        "identified storey. If a drawing shows a different subset of elevations "
        "the ranking cannot hold and then no comparison is made. A difference is "
        "an item to investigate, not a confirmed error."
    ),
)
