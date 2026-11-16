"""PDF cover in English (EV-15B-3c).

The cover is a bounded summary: report property rows, the project meta line and
the scope line. The Icelandic templates are copied character for character from
the former literals in ``report_pdf._cover``.
"""
from __future__ import annotations

from .core import define

TABLE_PROPERTY = define(
    "rcv.table.property", is_="Skýrslueiginleiki", en="Report property"
)
TABLE_VALUE = define("rcv.table.value", is_="Gildi", en="Value")

ROW_REVISION = define("rcv.row.revision", is_="Skýrsluútgáfa", en="Report revision")
ROW_DATE = define("rcv.row.date", is_="Skýrsludagur", en="Report date")
ROW_RUN = define(
    "rcv.row.run", is_="Greiningarauðkenni (keyrsla)", en="Analysis ID (run)"
)
ROW_AUTHOR = define("rcv.row.author", is_="Tilkynnt af", en="Reported by")
ROW_FILES = define(
    "rcv.row.files", is_="Fjöldi teikniskráa", en="Number of drawing files"
)
ROW_PAGES = define("rcv.row.pages", is_="Fjöldi blaðsíðna", en="Number of pages")
ROW_INCLUDED = define(
    "rcv.row.included", is_="Niðurstöður í skýrslu", en="Findings in the report"
)

SCOPE_LINE = define("rcv.scope.line", is_="Umfang: {scope}", en="Scope: {scope}")

PROJECT_UNNAMED = define(
    "rcv.project.unnamed", is_="Ónefnt verkefni", en="Unnamed project"
)
PROJECT_NUMBER = define(
    "rcv.project.number", is_="Verknúmer: {number}", en="Project number: {number}"
)
PROJECT_DISCIPLINE = define(
    "rcv.project.discipline",
    is_="Fagsvið: {discipline}",
    en="Discipline: {discipline}",
)
PROJECT_STAGE = define(
    "rcv.project.stage", is_="Stig: {stage}", en="Stage: {stage}"
)
