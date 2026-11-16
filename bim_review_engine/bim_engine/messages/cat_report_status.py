"""PDF report execution-status labels and callouts (EV-15B-3a).

Computed on read from the same execution projection the PDF already builds;
never stored. These labels are CLAIM-BEARING for the execution and coverage
status (what completed, what did not, and that a completed run is not by itself
a complete engineering review). The Icelandic templates are copied character
for character from the former literals in ``report_pdf``.
"""
from __future__ import annotations

from .core import define
from .cat_report_limitations import V1_DETAIL_TASKS as _V1_DETAIL_TASKS

# -- execution labels ---------------------------------------------------------
EXEC_V2_FAILED = define(
    "rps.exec.v2_failed",
    is_="Mistókst - verkfræðilegri yfirferð lauk ekki",
    en="Failed - the engineering review did not complete",
)
EXEC_INTERRUPTED = define(
    "rps.exec.interrupted", is_="Rofið - hægt að halda áfram", en="Interrupted - can be resumed"
)
EXEC_STOPPED = define(
    "rps.exec.stopped", is_="Stöðvað - hægt að halda áfram", en="Stopped - can be resumed"
)
EXEC_PAUSED = define(
    "rps.exec.paused", is_="Í bið - hægt að halda áfram", en="Paused - can be resumed"
)
EXEC_RUNNING = define("rps.exec.running", is_="Í vinnslu", en="In progress")
EXEC_FAILED = define("rps.exec.failed", is_="Mistókst", en="Failed")
EXEC_V1_FAILED = define(
    "rps.exec.v1_failed",
    is_="Mistókst - sjónræn greining tókst ekki",
    en="Failed - the visual analysis did not succeed",
)
EXEC_COMPLETED_WITH_FAILURES = define(
    "rps.exec.completed_with_failures",
    is_="Lokið með villum - {detail}",
    en="Completed with errors - {detail}",
)
EXEC_V1_UNKNOWN = define(
    "rps.exec.v1_unknown",
    is_="Óvíst - staða sjónrænnar greiningar ekki staðfest",
    en="Unknown - the status of the visual analysis is not confirmed",
)
EXEC_INCOMPLETE = define("rps.exec.incomplete", is_="Ólokið eða hluta", en="Incomplete or partial")
EXEC_COMPLETED_WITH_LIMITS = define(
    "rps.exec.completed_with_limits",
    is_="Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta",
    en="Computer processing complete; the engineering review is partial",
)
EXEC_COMPLETED = define("rps.exec.completed", is_="Lokið", en="Complete")

# Status detail fragments ("; ..." as the former string concatenations had them).
EXEC_DETAIL_TASKS = _V1_DETAIL_TASKS
EXEC_DETAIL_PAGES_FAILED = define(
    "rps.exec.detail.pages_failed",
    is_="; {n} blaðsíður mistókust",
    en="; {n} pages failed",
)
EXEC_DETAIL_PAGES_NOT_FULL = define(
    "rps.exec.detail.pages_not_full",
    is_="; {n} blaðsíður ekki fullgreindar",
    en="; {n} pages not fully analysed",
)

# -- coverage labels (the rule set that actually ran) ------------------------
COVERAGE_FULLY_ANALYZED = define(
    "rps.coverage.fully_analyzed",
    is_="Lesþekja og auðkenning full; verkfræðireglur keyrðar",
    en="Reading and identity coverage complete; engineering rules ran",
)
COVERAGE_WITH_FINDINGS = define(
    "rps.coverage.analyzed_with_findings",
    is_="Verkfræðireglur keyrðar; niðurstöður til yfirferðar",
    en="Engineering rules ran; findings for review",
)
COVERAGE_NO_FINDINGS = define(
    "rps.coverage.analyzed_with_no_reportable_findings",
    is_="Verkfræðireglur keyrðar; engar tillögur",
    en="Engineering rules ran; no suggestions",
)
COVERAGE_PARTIAL = define(
    "rps.coverage.partially_analyzed",
    is_="Hlutaþekja; verkfræðilegri yfirferð er ekki lokið",
    en="Partial coverage; the engineering review is not complete",
)
COVERAGE_NOT_ANALYZED = define(
    "rps.coverage.not_analyzed",
    is_="Ógreint; engin verkfræðileg þekja",
    en="Not analysed; no engineering coverage",
)
COVERAGE_NOT_EVALUATED = define(
    "rps.coverage.not_evaluated", is_="Þekja ekki metin", en="Coverage not assessed"
)
COVERAGE_DEFAULT = define(
    "rps.coverage.default",
    is_="Staðbundin greining; verkfræðileg þekja ekki mæld",
    en="Local analysis; engineering coverage not measured",
)

# -- coverage values ----------------------------------------------------------
COVERAGE_FULL = define(
    "rps.coverage.full", is_="Full verkfræðileg þekja", en="Full engineering coverage"
)
COVERAGE_V2_FAILED = define(
    "rps.coverage.v2_failed",
    is_="Hlutaþekja - V2 keyrsla mistókst",
    en="Partial coverage - the V2 run failed",
)
COVERAGE_V2_INTERRUPTED = define(
    "rps.coverage.v2_interrupted",
    is_="Hlutaþekja - V2 keyrsla rofnaði",
    en="Partial coverage - the V2 run was interrupted",
)
COVERAGE_V2_STOPPED = define(
    "rps.coverage.v2_stopped",
    is_="Hlutaþekja - V2 keyrsla stöðvuð",
    en="Partial coverage - the V2 run was stopped",
)
COVERAGE_V2_PAUSED = define(
    "rps.coverage.v2_paused",
    is_="Hlutaþekja - V2 keyrsla í bið",
    en="Partial coverage - the V2 run is paused",
)
COVERAGE_V2_UNRESOLVED = define(
    "rps.coverage.v2_unresolved",
    is_="Hlutaþekja - {n} óleyst atriði",
    en="Partial coverage - {n} unresolved items",
)
COVERAGE_V1_FAILED = define(
    "rps.coverage.v1_failed",
    is_="Hlutaþekja - sjónræn greining mistókst",
    en="Partial coverage - the visual analysis failed",
)
COVERAGE_V1_INTERRUPTED = define(
    "rps.coverage.v1_interrupted",
    is_="Hlutaþekja - sjónræn greining rofnaði",
    en="Partial coverage - the visual analysis was interrupted",
)
COVERAGE_V1_STOPPED = define(
    "rps.coverage.v1_stopped",
    is_="Hlutaþekja - sjónræn greining stöðvaðist",
    en="Partial coverage - the visual analysis was stopped",
)
COVERAGE_V1_PAUSED = define(
    "rps.coverage.v1_paused",
    is_="Hlutaþekja - sjónræn greining í bið",
    en="Partial coverage - the visual analysis is paused",
)
COVERAGE_V1_RUNNING = define(
    "rps.coverage.v1_running",
    is_="Hlutaþekja - sjónræn greining í vinnslu",
    en="Partial coverage - the visual analysis is in progress",
)
COVERAGE_V1_FAILURES = define(
    "rps.coverage.v1_failures",
    is_=(
        "Hlutaþekja - {n} af {m} sjónrænum "
        "verkum mistókust"
        "{pages}"
    ),
    en=(
        "Partial coverage - {n} of {m} visual "
        "tasks failed"
        "{pages}"
    ),
)
COVERAGE_V1_NOT_FULL = define(
    "rps.coverage.v1_not_full",
    is_="Hlutaþekja - {n} af {m} blaðsíðum ekki fullgreindar",
    en="Partial coverage - {n} of {m} pages not fully analysed",
)
COVERAGE_V1_UNKNOWN = define(
    "rps.coverage.v1_unknown",
    is_="Hlutaþekja - staða sjónrænnar greiningar óþekkt",
    en="Partial coverage - the status of the visual analysis is unknown",
)
COVERAGE_PARTIAL_PREFIX = define(
    "rps.coverage.partial_prefix",
    is_="Hlutaþekja - {label}",
    en="Partial coverage - {label}",
)
COVERAGE_APPEND_GAP = define(
    "rps.coverage.append_gap",
    is_="{coverage}; {label}",
    en="{coverage}; {label}",
)

# Same-sheet cross-view gap labels inside the coverage sentence.
GAP_FAILED = define(
    "rps.gap.failed",
    is_="samanburður milli sjónarhorna mistókst",
    en="the comparison between views failed",
)
GAP_STOPPED = define(
    "rps.gap.stopped",
    is_="samanburður milli sjónarhorna stöðvaðist",
    en="the comparison between views was stopped",
)
GAP_INTERRUPTED = define(
    "rps.gap.interrupted",
    is_="samanburður milli sjónarhorna rofnaði",
    en="the comparison between views was interrupted",
)
GAP_OTHER = define(
    "rps.gap.other",
    is_="samanburður milli sjónarhorna lauk ekki (staða {status})",
    en="the comparison between views did not complete (status {status})",
)

# -- V1 visual callout --------------------------------------------------------
CALLOUT_PRESERVE = define(
    "rps.callout.preserve",
    is_=(
        "Fyrirliggjandi V1 samanburðarniðurstöður haldast sýnilegar en krefjast "
        "mannlegrar yfirferðar."
    ),
    en=(
        "The existing V1 comparison findings remain visible but require "
        "human review."
    ),
)
CALLOUT_COMPLETED_WITH_FAILURES = define(
    "rps.callout.completed_with_failures",
    is_="V1 SJÓNRÆN GREINING: Lokið með villum - {detail}. {preserve}",
    en="V1 VISUAL ANALYSIS: Completed with errors - {detail}. {preserve}",
)
CALLOUT_FAILED = define(
    "rps.callout.failed",
    is_="V1 SJÓNRÆN GREINING: Mistókst. Verkfræðileg þekja er ekki full. {preserve}",
    en="V1 VISUAL ANALYSIS: Failed. Engineering coverage is not complete. {preserve}",
)
CALLOUT_STOPPED = define(
    "rps.callout.stopped",
    is_=(
        "V1 SJÓNRÆN GREINING: Stöðvað. Verkfræðileg þekja er ekki full og hægt "
        "er að halda áfram."
    ),
    en=(
        "V1 VISUAL ANALYSIS: Stopped. Engineering coverage is not complete and the "
        "run can be resumed."
    ),
)
CALLOUT_INTERRUPTED = define(
    "rps.callout.interrupted",
    is_=(
        "V1 SJÓNRÆN GREINING: Rofið. Verkfræðileg þekja er ekki full og hægt er "
        "að halda áfram."
    ),
    en=(
        "V1 VISUAL ANALYSIS: Interrupted. Engineering coverage is not complete and the "
        "run can be resumed."
    ),
)
CALLOUT_PAUSED = define(
    "rps.callout.paused",
    is_=(
        "V1 SJÓNRÆN GREINING: Í bið. Verkfræðileg þekja er ekki full fyrr en "
        "henni er haldið áfram og henni lokið."
    ),
    en=(
        "V1 VISUAL ANALYSIS: Paused. Engineering coverage is not complete until the "
        "run is resumed and finished."
    ),
)
CALLOUT_RUNNING = define(
    "rps.callout.running",
    is_=(
        "V1 SJÓNRÆN GREINING: Enn í vinnslu. Verkfræðileg þekja er ekki full "
        "fyrr en henni lýkur."
    ),
    en=(
        "V1 VISUAL ANALYSIS: Still running. Engineering coverage is not complete "
        "until it finishes."
    ),
)
CALLOUT_COMPLETED_WITH_LIMITS = define(
    "rps.callout.completed_with_limits",
    is_=(
        "V1 SJÓNRÆN GREINING: "
        "{n} af {m} blaðsíðum eru ekki fullgreindar. "
        "Verkfræðileg þekja er ekki full fyrir það umfang."
    ),
    en=(
        "V1 VISUAL ANALYSIS: "
        "{n} of {m} pages are not fully analysed. "
        "Engineering coverage is not complete for that scope."
    ),
)
CALLOUT_UNKNOWN = define(
    "rps.callout.unknown",
    is_=(
        "V1 SJÓNRÆN GREINING: Staða er ekki staðfest í vistuðum gögnum; ekki er "
        "hægt að fullyrða fulla verkfræðilega þekju."
    ),
    en=(
        "V1 VISUAL ANALYSIS: The status is not confirmed in the recorded data; full "
        "engineering coverage cannot be asserted."
    ),
)

# -- provider mode label (one short line in the summary table) ---------------
PROVIDER_MODE_EXTERNAL = define(
    "rps.provider.external_confirmed",
    is_="Staðbundin greining + staðfest utanaðkomandi AI ({n})",
    en="Local analysis + confirmed external AI ({n})",
)
PROVIDER_MODE_ATTEMPTED_REFUSED = define(
    "rps.provider.attempted_refused",
    is_="Staðbundin greining; utanaðkomandi AI-tilraun hafnað staðbundið ({n})",
    en="Local analysis; an external AI attempt was refused locally ({n})",
)
PROVIDER_MODE_SCRIPTED = define(
    "rps.provider.scripted",
    is_="Staðbundin greining (prófunarsvör)",
    en="Local analysis (test responses)",
)
PROVIDER_MODE_OFFLINE = define(
    "rps.provider.offline",
    is_="Staðbundin greining (engin AI-sending)",
    en="Local analysis (no AI transmission)",
)
PROVIDER_MODE_CONFIGURED_NOT_INVOKED = define(
    "rps.provider.configured_not_invoked",
    is_="Staðbundin greining; AI uppsett en engin köllun skráð",
    en="Local analysis; AI configured but no call recorded",
)
PROVIDER_MODE_NO_VISUAL_PASS = define(
    "rps.provider.no_visual_pass",
    is_="Staðbundin greining; engin sjónræn AI-keyrsla skráð",
    en="Local analysis; no visual AI run recorded",
)
PROVIDER_MODE_UNKNOWN = define(
    "rps.provider.unknown",
    is_="Óvíst hvort utanaðkomandi AI var notuð",
    en="Unknown whether external AI was used",
)

# -- source verification callout ---------------------------------------------
SOURCE_DETAIL_ROOT_UNAVAILABLE = define(
    "rps.source.detail.root_unavailable",
    is_="Upprunamappa greiningarinnar er ekki aðgengileg.",
    en="The analysis source folder is unavailable.",
)
SOURCE_DETAIL_PARTLY_UNVERIFIABLE = define(
    "rps.source.detail.partly_unverifiable",
    is_="Sumar upprunaskrár er ekki hægt að sannreyna í núverandi stöðu.",
    en="Some source files cannot be verified in their current state.",
)
SOURCE_CALLOUT = define(
    "rps.source.callout",
    is_=(
        "VIÐVÖRUN — UPPRUNAGÖGN EKKI STAÐFEST: "
        "{detail}"
        " Ekki er hægt að staðfesta að skrárnar séu óbreyttar, svo núverandi "
        "vélræn staðfesting er felld niður þar til sannreyning tekst. Þetta er "
        "ekki fullyrðing um að skrárnar hafi breyst; mannleg yfirferð og "
        "sögulegar niðurstöður eru varðveittar."
    ),
    en=(
        "WARNING — SOURCE DATA NOT CONFIRMED: "
        "{detail}"
        " It cannot be confirmed that the files are unchanged, so the current "
        "machine confirmation is withheld until verification succeeds. This is "
        "not an assertion that the files have changed; the human review and "
        "historical findings are retained."
    ),
)

# -- finding-text language notice (English mode only) ------------------------
ENGLISH_NOTICE = define(
    "rps.english.notice",
    is_=(
        "Enskur texti er til fyrir {complete} af {total} niðurstöðum í skýrslunni; "
        "{missing} niðurstaða/niðurstöður eru sýndar að hluta eða öllu leyti á íslensku "
        "því ekkert enskt textaafrit er vistað fyrir hluta textans (t.d. voru þær "
        "greindar áður en enskur texti var til)."
    ),
    en=(
        "English text is available for {complete} of {total} findings in this report; "
        "the remaining {missing} finding(s) are shown wholly or partly in Icelandic "
        "because no English text is stored for part of their text (for example, they "
        "were analysed before English text existed)."
    ),
)
