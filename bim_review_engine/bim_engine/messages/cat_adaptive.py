"""Adaptive-control plan limitation text (EV-15B-2b).

The four ``plan`` sentences are produced by ``adaptive_analysis._plan_limitations``
and stored in the plan JSON; the two ``summary`` sentences are computed on read by
``plan_limitations_for_contract``; the two ``fail`` sentences report a planning or
outcome-recording failure. Icelandic is copied verbatim from the former f-strings;
English keeps every coverage caveat ("not asserted", "not as acceptance").
"""
from __future__ import annotations

from .core import define

PLAN_RASTER = define(
    "ad.plan.raster",
    is_=(
        "{n} blaðsíða/-síður byggja á raster-/blandaðri sönnun; aðeins "
        "staðbundin OCR og þær athuganir sem eigið nám er hægt að staðfesta "
        "eru framkvæmdar."
    ),
    en=(
        "{n} page(s) rest on raster/mixed evidence; only local OCR and the "
        "checks that the analysis itself can confirm are carried out."
    ),
)

PLAN_UNASSOCIATED = define(
    "ad.plan.unassociated",
    is_=(
        "Á {n} blaðsíðu/-síðum eru studdar víddarmerkingar án lokaðs "
        "rúmfræðilegs viðfangs; sams-stæðu-/tvítektarathugun gat ekki verið "
        "framkvæmd fyrir þær."
    ),
    en=(
        "On {n} page(s) there are supported dimension annotations without a "
        "closed geometric subject; the correspondence/duplicate check could "
        "not be carried out for them."
    ),
)

PLAN_UNKNOWN_DISCIPLINE = define(
    "ad.plan.unknown_discipline",
    is_=(
        "{n} blaðsíða/-síður hafa ekki auðkennt faggrein; eingöngu almenn "
        "skjalleg og vélræn rúmfræðileg athugun var beitt. Faggreinastýrðar "
        "athuganir eru ekki til í þessari útgáfu."
    ),
    en=(
        "{n} page(s) have no recognised discipline; only general documentary "
        "and mechanical geometric checks were applied. Discipline-specific "
        "checks do not exist in this version."
    ),
)

PLAN_UNSUPPORTED = define(
    "ad.plan.unsupported",
    is_=(
        "R-C1 og R-G1 (einhleyp merki-til-sýnar- og númerasamræmisathugun) "
        "eru ekki studdar í þessari útgáfu; aðeins vélræna undirmengið "
        "(R-B1/R-F1/R-D1) er metið og sjálfstæð sýnarsamsvörun er ekki "
        "fullyrt."
    ),
    en=(
        "R-C1 and R-G1 (single-callout marker-to-view and number "
        "consistency checks) are not supported in this version; only the "
        "mechanical subset (R-B1/R-F1/R-D1) is assessed and independent view "
        "correspondence is not asserted."
    ),
)

SUMMARY_PLAN = define(
    "ad.summary.plan",
    is_=(
        "Aðlögunarstýring: {pages} blaðsíður greindar "
        "(native rúmfræði {native}, native texti {documentary}, raster/OCR "
        "{raster}, blönduð {mixed}). {unsupported} studdar athuganir eru ekki "
        "útfærðar (R-C1/R-G1) og eru sýndar sem takmörkun, ekki sem samþykki."
    ),
    en=(
        "Adaptive control: {pages} page(s) analysed (native geometry "
        "{native}, native text {documentary}, raster/OCR {raster}, mixed "
        "{mixed}). {unsupported} supported checks are not implemented "
        "(R-C1/R-G1) and are shown as a limitation, not as acceptance."
    ),
)

SUMMARY_DUPLICATE = define(
    "ad.summary.duplicate",
    is_=(
        "Tvítektar-/misræmisathugun á sama mælda bili: {corroborated} "
        "staðfest samhljóða og {conflicting} misræmi á {pages} blaðsíðum."
    ),
    en=(
        "Duplicate/inconsistency check on the same measured interval: "
        "{corroborated} confirmed agreement(s) and {conflicting} "
        "inconsistency(ies) on {pages} page(s)."
    ),
)

FAIL_PLAN = define(
    "ad.fail.plan",
    is_=(
        "Aðlögunarstýring gat ekki greint sönnunargögn þessarar keyrslu "
        "({name}); þekja er ekki fullyrt."
    ),
    en=(
        "Adaptive control could not interpret the evidence of this run "
        "({name}); coverage is not asserted."
    ),
)

FAIL_OUTCOME = define(
    "ad.fail.outcome",
    is_=(
        "Aðlögunarstýring gat ekki skráð niðurstöður sínar ({name}); þekja "
        "er ekki fullyrt."
    ),
    en=(
        "Adaptive control could not record its results ({name}); coverage is "
        "not asserted."
    ),
)
