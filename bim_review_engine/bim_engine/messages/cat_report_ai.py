"""PDF report AI/provider provenance section in English (EV-15B-3d).

The section states, from persisted accounting only, whether an external provider
was configured, attempted, used or unknown. The Icelandic templates are copied
character for character from the former literals in ``report_pdf._ai_section``;
every negation and every "does not confirm" statement is kept.

Claim-bearing: the conclusion sentences (``rai.concl.*``) and the fixture
callout. None of them asserts that a response was usable, that a configured
provider was used, or that a refusal was a transmission.
"""
from __future__ import annotations

from .core import define


# -- heading and table chrome ------------------------------------------------
HEADING = define(
    "rai.heading", is_="Uppruni niðurstaðna", en="Origin of results"
)
TH_ITEM = define("rai.th.item", is_="Þáttur", en="Item")
TH_VALUE = define("rai.th.value", is_="Gildi", en="Value")
TH_STATUS = define("rai.th.status", is_="Staða", en="Status")

# -- row labels --------------------------------------------------------------
ROW_MODE = define("rai.row.mode", is_="Greiningarhamur", en="Analysis mode")
ROW_MODEL = define("rai.row.model", is_="Líkan", en="Model")
ROW_CONFIRMED = define(
    "rai.row.confirmed",
    is_="Staðfest utanaðkomandi svör",
    en="Confirmed external responses",
)
ROW_HTTP = define("rai.row.http", is_="HTTP-staða", en="HTTP status")
ROW_PARSED = define(
    "rai.row.parsed",
    is_="Þar af tæknilega lesin (parse)",
    en="Of these, technically parsed",
)
ROW_LIVE = define("rai.row.live", is_="Lifandi beiðnir", en="Live requests")
ROW_REFUSALS = define(
    "rai.row.refusals", is_="Staðbundin höfnun", en="Local refusal"
)
ROW_SCRIPTED = define("rai.row.scripted", is_="Prófunarsvör", en="Test responses")
ROW_VISUAL = define(
    "rai.row.visual",
    is_="Líkansniðurstöður (utanaðkomandi)",
    en="Model findings (external)",
)
ROW_OCR = define(
    "rai.row.ocr",
    is_="Staðbundnar OCR-studdaðar niðurstöður",
    en="Local OCR-supported findings",
)
ROW_OBSERVATIONS = define(
    "rai.row.observations", is_="Líkanathuganir", en="Model observations"
)
ROW_INPUT_TOKENS = define(
    "rai.row.input_tokens", is_="Inntakstókar", en="Input tokens"
)
ROW_OUTPUT_TOKENS = define(
    "rai.row.output_tokens", is_="Úttakstókar", en="Output tokens"
)
ROW_MEASURED_COST = define(
    "rai.row.measured_cost",
    is_="Mældur kostnaður (USD)",
    en="Measured cost (USD)",
)
ROW_ESTIMATED_COST = define(
    "rai.row.estimated_cost",
    is_="Hámarksáætlun (USD)",
    en="Maximum estimate (USD)",
)
ROW_AUTHORIZATION = define("rai.row.authorization", is_="Heimild", en="Authorisation")
ROW_CONCLUSION = define("rai.row.conclusion", is_="Ályktun", en="Conclusion")
ROW_SERVICE = define(
    "rai.row.service", is_="DeepSeekþjónusta", en="DeepSeek service"
)

# -- mode / service values ---------------------------------------------------
MODE_EXTERNAL = define(
    "rai.mode.external",
    is_="Staðbundin greining + staðfest utanaðkomandi AI",
    en="Local analysis + confirmed external AI",
)
MODE_ATTEMPTED = define(
    "rai.mode.attempted",
    is_="Staðbundin greining; utanaðkomandi tilraun hafnað staðbundið",
    en="Local analysis; external attempt refused locally",
)
MODE_SCRIPTED = define(
    "rai.mode.scripted",
    is_="Staðbundin prófun (scripted fixture)",
    en="Local test (scripted fixture)",
)
MODE_LOCAL = define(
    "rai.mode.local", is_="Staðbundin greining", en="Local analysis"
)
MODE_LOCAL_NO_SEND = define(
    "rai.mode.local_no_send",
    is_="Staðbundin greining (engin utanaðkomandi sending)",
    en="Local analysis (no external transmission)",
)
MODE_UNKNOWN = define("rai.mode.unknown", is_="Óvíst", en="Unknown")
SERVICE_CONFIGURED_NONE = define(
    "rai.service.configured_none",
    is_="Uppsett en engin köllun eða svar skráð",
    en="Configured but no call or response recorded",
)
SERVICE_NOT_USED = define("rai.service.not_used", is_="Ekki notuð", en="Not used")
SERVICE_NO_VISUAL = define(
    "rai.service.no_visual",
    is_="Engin sjónræn greining skráð",
    en="No visual analysis recorded",
)
SERVICE_UNCONFIRMED = define(
    "rai.service.unconfirmed", is_="Ekki staðfest", en="Not confirmed"
)
ATTEMPTED_DETAIL = define(
    "rai.attempted_detail",
    is_="Uppsett; {n} tilraun(ir) hafnað staðbundið",
    en="Configured; {n} attempt(s) refused locally",
)
ZERO = define("rai.zero", is_="0", en="0")
UNKNOWN = define("rai.unknown", is_="Óþekkt", en="Unknown")
AUTHORIZATION_STORED = define(
    "rai.authorization.stored",
    is_="Vistuð, efnisbundin heimild fyrir þessu verkefni",
    en="Stored, content-bound authorisation for this project",
)

# -- conclusions (claim-bearing) --------------------------------------------
CONCLUSION_EXTERNAL = define(
    "rai.concl.external",
    is_=(
        "Staðfest samskipti við utanaðkomandi þjónustu. Það staðfestir "
        "ekki að hvert svar hafi skilað nothæfri verkfræðiniðurstöðu og "
        "segir ekki eitt um hvaða efni var sent."
    ),
    en=(
        "Confirmed communication with an external service. That does not "
        "confirm that each response produced a usable engineering result and "
        "says nothing about which material was sent."
    ),
)
CONCLUSION_REFUSED = define(
    "rai.concl.refused",
    is_=(
        "Ekkert utanaðkomandi svar barst; tilraunin var hafnað áður en "
        "sending átti sér stað. Niðurstöður í skýrslunni eru staðbundnar "
        "eða óstuddar tillögur."
    ),
    en=(
        "No external response was received; the attempt was refused before "
        "any transmission took place. The findings in the report are local "
        "or unsupported proposals."
    ),
)
CONCLUSION_SCRIPTED = define(
    "rai.concl.scripted",
    is_=(
        "Engin raunveruleg sending átti sér stað; prófunarsvör eru ekki "
        "líkan í beinni notkun og ekki staðfesting á utanaðkomandi notkun."
    ),
    en=(
        "No real transmission took place; test responses are not a live "
        "model and are not a confirmation of external use."
    ),
)
CONCLUSION_CONFIGURED = define(
    "rai.concl.configured",
    is_=(
        "Ekki er hægt að staðfesta hvort þjónustan var notuð; engin "
        "beiðni og ekkert svar eru skráð. Skýrslan fullyrðir ekki að "
        "greiningin hafi verið alfarið staðbundin."
    ),
    en=(
        "It cannot be confirmed whether the service was used; no request "
        "and no response are recorded. The report does not assert that the "
        "analysis was wholly local."
    ),
)
CONCLUSION_NO_VISUAL = define(
    "rai.concl.no_visual",
    is_=(
        "Engin sjónræn AI-keyrsla er skráð í þessari lotu; skýrslan "
        "fullyrðir hvorki notkun né útilokun utanaðkomandi þjónustu."
    ),
    en=(
        "No visual AI run is recorded in this batch; the report asserts "
        "neither use nor exclusion of an external service."
    ),
)
CONCLUSION_UNKNOWN = define(
    "rai.concl.unknown",
    is_=(
        "Ekki er hægt að staðfesta hvort utanaðkomandi þjónusta var "
        "notuð; bókhald um beiðnir/svör vantar eða er óljóst. Skýrslan "
        "fullyrðir ekki að greiningin sé staðbundin."
    ),
    en=(
        "It cannot be confirmed whether an external service was used; the "
        "record of requests/responses is missing or unclear. The report does "
        "not assert that the analysis is local."
    ),
)
CONCLUSION_LOCAL = define(
    "rai.concl.local",
    is_=(
        "Öll greining í skýrslunni er staðbundin; staðbundin OCR krefst "
        "engra utanaðkomandi þjónustu."
    ),
    en=(
        "All analysis in the report is local; local OCR requires no "
        "external service."
    ),
)
FIXTURE_CALLOUT = define(
    "rai.callout.fixture",
    is_=(
        "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
        "raunveruleg sending átti sér stað."
    ),
    en=(
        "This run used test responses (offline fixture); no real "
        "transmission took place."
    ),
)
