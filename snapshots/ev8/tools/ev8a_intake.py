"""EV-8A: blind intake of public drawing sets in every discipline.

The phase asks one question: does the UNCHANGED application behave sanely on
real drawings it has never seen, across disciplines and producers? Nothing here
changes production code, a rule, a threshold, a schema or a version. The tool

1. acquires a small, owner-authorised set of PUBLIC PDFs (limits: at most 12
   families, 80 files, 2 GB, 150 MB per file, one listed domain at a time,
   robots.txt honoured, 1 request/second, no login/registration/CAPTCHA),
2. characterises each family from PUBLIC counts only,
3. runs the ordinary production pipeline (bridge ``scan`` + ``pipeline``
   extract/index/detect with the accepted native comparison) into disposable
   data roots under ``%TEMP%``,
4. measures identity extraction, the EV-6A dimension funnel, the findings
   census, coverage honesty, non-drawing negatives and page/view role
   distributions, and
5. writes private reviewer overlays with the EV-6B/EV-7A renderer.

**Privacy (hard).** Standard output, ``results_8a.json``,
``docs/deepseek/corpus/INTAKE_MANIFEST.md`` and the report carry counts, family
codes, producer codes, discipline labels, rule ids and class names only. They
never carry drawing text, titles, drawing numbers, project names, file names,
individual URLs, printed values or coordinates. The private manifest (URLs,
original file names, per-file detail) and the private overlays live under
``%TEMP%\\kilo\\ev8a\\`` and are never read back into a published artefact. Raw
PDFs live only under ``C:\\Users\\goe\\Build\\drawing-corpus\\intake-1\\``
(outside the repository) and are never copied into it.

Usage (from the repository root, system python; PyMuPDF only, no OCR):

    python snapshots/ev8/tools/ev8a_intake.py acquire
    python snapshots/ev8/tools/ev8a_intake.py characterise
    python snapshots/ev8/tools/ev8a_intake.py run
    python snapshots/ev8/tools/ev8a_intake.py census \
        --out snapshots/ev8/results_8a.json
    python snapshots/ev8/tools/ev8a_intake.py overlays

The commands are deliberately resumable: an existing downloaded file with the
same size and SHA-256 is never fetched again, and a family whose persisted run
is completed is not re-run.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))
#: The EV-1..EV-7 measurement helpers are imported, never copied.
EV_TOOLS = REPO_ROOT / "snapshots" / "ev1" / "tools"
if str(EV_TOOLS) not in sys.path:
    sys.path.insert(0, str(EV_TOOLS))

PHASE = "EV-8A"

INTAKE_ROOT = Path(r"C:\Users\goe\Build\drawing-corpus\intake-1")
TEMP_ROOT = Path(os.environ.get("TEMP", r"C:\Users\goe\AppData\Local\Temp")) / "kilo" / "ev8a"
PRIVATE_MANIFEST = TEMP_ROOT / "private_manifest.json"
RUN_STATE = TEMP_ROOT / "run_state.json"
CHARACTERISTICS = TEMP_ROOT / "characteristics.json"
OVERLAY_INDEX = TEMP_ROOT / "index.json"

DB_FILENAME = "bim_review.sqlite3"
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"

MAX_FAMILIES = 12
MAX_FILES = 80
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
MAX_FILE_BYTES = 150 * 1024 * 1024
REQUEST_INTERVAL_S = 1.0
USER_AGENT = "Teikningayfirferd-intake/1.0 (private local testing)"

#: A page with fewer native characters than this is treated as raster.
MIN_NATIVE_TEXT_CHARS = 20

# Raster/text classification and characterisation constants (unit-tested).
LANGUAGE_STOPWORDS = {
    "is": ("og", "að", "er", "af", "fyrir", "með", "ekki", "sem", "það", "til"),
    "en": ("and", "the", "of", "for", "with", "not", "which", "that", "this", "from"),
}
IMPERIAL_UNIT_TOKENS = ('"', "''", "in.", "inch", "ft.", "feet", " psi", " psf")
METRIC_UNIT_TOKENS = ("mm", "m²", "m2", "m³")

#: Fixed discipline keyword list applied to sheet titles (label is unverified).
DISCIPLINE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("burdarthol", ("burðarþol", "burdarthol", "stoð", "stod", "bitar", "súlur", "sulur")),
    # "raflagnir" (electrical) contains "lagnir" (plumbing), so electrical is
    # tested before plumbing; "loftræstilagnir" stays ventilation.
    ("loftraesting", ("loftræs", "loftræst", "loftraest", "ventilation", "vifta", "kanal")),
    ("rafmagn", ("raf", "rafmagn", "lýsing", "lysing", "tafla", "streng", "ljós", "ljos")),
    ("lagnir", ("lagnir", "pípul", "pipul", "frágang", "fragang", "vatn", "holræsi", "holraesi")),
    ("arkitekt", ("arkitekt", "grunnmynd", "útlit", "utlit", "aðaluppdrátt", "adaluppdratt", "skráning")),
    ("lod", ("lóð", "lod", "landmót", "landmot", "útivist", "utivist", "girðing", "girding")),
    ("gotur_veitur", ("gata", "götur", "gotur", "vegur", "veitu", "stokk", "skolp", "asfalt", "gatnagerð")),
    ("brunahonnun", ("brunavarn", "brunahönnun", "brunahonnun", "slökkvitæki", "slokkvitaeki")),
)
OTHER_DISCIPLINE = "other"
NOT_A_DRAWING = "not_a_drawing"

#: Producer-string classes only; the raw string is never published.
PRODUCER_CLASSES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("revit_like", ("revit", "autodesk revit")),
    ("archicad_like", ("archicad", "graphisoft")),
    ("autocad_like", ("autocad", "autodesk", "bricscad", "dwg", "dxf")),
    ("vector_like", ("vectorworks", "nemetschek", "microstation", "solidworks")),
    ("scanner_like", ("scan", "scanner", "canon", "ricoh", "xerox", "kyocera", "hp ") ),
    ("office_like", ("word", "excel", "powerpoint", "libreoffice", "openoffice")),
)

# ---------------------------------------------------------------------------
# Candidate table (public URLs already published by the reviewer)
# ---------------------------------------------------------------------------

#: Family codes are neutral; the mapping to a project is private. ``kind`` is
#: ``drawing`` or ``text_negative`` (specification book, bill of quantities,
#: fire report) and is used only for the non-drawing negative check.
CANDIDATES: tuple[dict[str, Any], ...] = (
    {
        "family": "i1-f01",
        "discipline_hint": "multi",
        "kind": "text_negative",
        "candidates": (
            ("f01-1", "https://fundur.reykjavik.is/sites/default/files/agenda-items/utbodsbok_1_-_15350.pdf"),
            ("f01-2", "https://fundur.reykjavik.is/sites/default/files/agenda-items/utbodsbok_2_-_15350.pdf"),
        ),
    },
    {
        "family": "i1-f02",
        "discipline_hint": "burdarthol, lod, rafmagn",
        "kind": "drawing",
        "candidates": (
            (
                "f02-1",
                "https://reykjavik.is/sites/default/files/2023-06/Austurhei%C3%B0ar%20u%CC%81tivistarsv%C3%A6%C3%B0i%202022%20teikningar%20a%CC%81fangi%201.pdf",
            ),
            (
                "f02-2",
                "https://reykjavik.is/sites/default/files/2023-06/Austurhei%C3%B0ar%20u%CC%81tivistarsv%C3%A6%C3%B0i%202022%20teikningar%20a%CC%81fangi%202%20.pdf",
            ),
        ),
    },
    {
        "family": "i1-f03",
        "discipline_hint": "rafmagn",
        "kind": "drawing",
        "candidates": (
            (
                "f03-1",
                "https://reykjavik.is/sites/default/files/2022-11/15689%20Hagask%C3%B3li%20-%20n%C3%BDjar%20raflagnir%20.pdf",
            ),
        ),
    },
    {
        "family": "i1-f04",
        "discipline_hint": "rafmagn, loftraesting",
        "kind": "drawing",
        "candidates": (
            (
                "f04-1",
                "https://reykjavik.is/sites/default/files/15357_alftamyrarskoli_endurgerd_heimilisfraedistofu_-_raflagnir.pdf",
            ),
            (
                "f04-2",
                "https://reykjavik.is/sites/default/files/15359_alftamyrarskoli_endurgerd_heimilisfraedistofu_-_loftraestikerfi.pdf",
            ),
        ),
    },
    {
        "family": "i1-f05",
        "discipline_hint": "loftraesting",
        "kind": "drawing",
        "candidates": (
            (
                "f05-1",
                "https://www.gardabaer.is/media/2019-kirkjubol-staekkun-og-endurbaetur/Kirkjulundur-1_Loftraesiteikningar_20190404.pdf",
            ),
        ),
    },
    {
        "family": "i1-f06",
        "discipline_hint": "arkitekt, burdarthol, lagnir, rafmagn, loftraesting",
        "kind": "drawing",
        "candidates": (
            (
                "f06-1",
                "https://www.gardabaer.is/media/2022-busetukjarni-brekkuasi/Loftraesilagnateikningar.pdf",
            ),
        ),
        # One link hop on the listed tender page directory (same domain), only
        # drawing PDFs and the bill of quantities are taken from it.
        "directory": "https://www.gardabaer.is/media/2022-busetukjarni-brekkuasi/",
        "directory_cap": 7,
    },
    {
        "family": "i1-f07",
        "discipline_hint": "gotur_veitur",
        "kind": "drawing",
        "candidates": (
            (
                "f07-1",
                "https://www.gardabaer.is/media/2020-utbod-eskias-storas-gatnagerd-og-lagnir/Eskias-Storas-Gatnagerd-og-lagnir-Teikningar.pdf",
            ),
        ),
    },
    {
        "family": "i1-f08",
        "discipline_hint": "gotur_veitur",
        "kind": "drawing",
        "candidates": (
            ("f08-1", "https://www.vegagerdin.is/media/2024/06/3.-teikningar-1.pdf"),
            ("f08-2", "https://www.vegagerdin.is/media/2023/04/hluti-c-veitur-uppdraettir.pdf"),
            ("f08-3", "https://www.vegagerdin.is/media/2026/07/1-p4_p6_fdr_2024.09.04_teikningahefti.pdf"),
        ),
    },
    {
        "family": "i1-f09",
        "discipline_hint": "gotur_veitur",
        "kind": "drawing",
        "candidates": (
            (
                "f09-1",
                "https://www.vegagerdin.is/media/2026/04/saebrautarstokkur_forhonnun_teikningahefti-1.pdf",
            ),
        ),
    },
    {
        "family": "i1-f10",
        "discipline_hint": "arkitekt",
        "kind": "drawing",
        "candidates": (
            (
                "f10-1",
                "https://www.kopavogur.is/static/extras/files/7322-skemmuvegur-48-10.5.2025-a-106-grunnmynd-utlit-og-skraningartafla-uppfaert1201.pdf",
            ),
            ("f10-2", "https://www.kopavogur.is/static/extras/files/uppdraettir-dags.-18.-februar-20261311.pdf"),
            ("f10-3", "https://kopavogur.is/static/extras/files/uppdrattur-dags.-8.-november-2024-11155.pdf"),
        ),
    },
    {
        "family": "i1-f11",
        "discipline_hint": "arkitekt",
        "kind": "drawing",
        "candidates": (
            (
                "f11-1",
                "https://reykjanesbaer.is/static/files/Fundargerdir/umhverfis_skipulagsrad/2024/353/12.-7623_-_fitjabraut__-_adaluppdraettir_ii.pdf",
            ),
            (
                "f11-2",
                "https://reykjanesbaer.is/static/files/Fundargerdir/umhverfis_skipulagsrad/2025/356/4._valhallarbraut_744_adaluppdrattur_09.12.2024.pdf",
            ),
            (
                "f11-3",
                "https://reykjanesbaer.is/static/files/Fundargerdir/umhverfis_skipulagsrad/2024/353/09.-valhallarbraut_761_adaluppdrattur_31.10.24_sett.pdf",
            ),
        ),
    },
    {
        "family": "i1-f12",
        "discipline_hint": "arkitekt, brunahonnun",
        "kind": "drawing",
        "candidates": (
            (
                "f12-1",
                "https://www.grundarfjordur.is/static/files/uppfaerdur-adaluppdrattur-fyrir-grenndarkynningu-12.12.2024.pdf",
            ),
        ),
    },
    {
        # Replacement for a family whose only listed candidate is far above the
        # 150 MB per-file limit (recorded, not downloaded).
        "family": "i1-f13",
        "discipline_hint": "industrial, rafmagn, veitur",
        "kind": "drawing",
        "candidates": (
            (
                "f13-1",
                "https://ust.is/library/Skrar/Atvinnulif/Starfsleyfi/i-auglysingu/2010/Hringras/Hringras_Akureyri_-_Teikningar.pdf",
            ),
        ),
    },
    {
        # Replacement for the unreachable source rows; building-permit
        # aðaluppdrættir from two further municipalities.
        "family": "i1-f16",
        "discipline_hint": "arkitekt",
        "kind": "drawing",
        "candidates": (
            ("f16-1", "https://www.herak.is/static/extras/files/2024-62-husateikningar2835.pdf"),
            (
                "f16-2",
                "https://uppsveitir.midja.is/Teikningar/L167228%20Adal%202022%20breytt.pdf",
            ),
        ),
    },
)


# ---------------------------------------------------------------------------
# Small pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_raster_page(text: str) -> str:
    """``native_text`` or ``raster`` by the persisted-character threshold."""

    return "native_text" if len((text or "").strip()) >= MIN_NATIVE_TEXT_CHARS else "raster"


def page_size_class(width_pt: float, height_pt: float) -> str:
    """ISO A-series class from the page box (longest side first)."""

    long_side = max(float(width_pt), float(height_pt))
    short_side = min(float(width_pt), float(height_pt))
    series = (
        (2384, 1684, "A0"),
        (1684, 1191, "A1"),
        (1191, 842, "A2"),
        (842, 595, "A3"),
        (595, 420, "A4"),
        (420, 297, "A5"),
    )
    for long_max, short_max, name in series:
        if long_side <= long_max + 12 and short_side <= short_max + 12:
            if long_side >= long_max - 40:
                return name
    if long_side > 2384:
        return "A0+"
    if long_side < 420:
        return "smaller_than_A5"
    # Between standard sizes: report the next smaller class it exceeds.
    for long_max, _short_max, name in series:
        if long_side <= long_max:
            return name
    return "A0+"


def language_hint(text: str) -> str:
    """``is``/``en``/``other`` by stopword counts; never returns the text."""

    lowered = (text or "").lower()
    words = re.findall(r"[a-záðéíóúýþæö]+", lowered)
    if not words:
        return "other"
    counts: dict[str, int] = {}
    for code, stopwords in LANGUAGE_STOPWORDS.items():
        counts[code] = sum(1 for word in words if word in stopwords)
    best = max(counts, key=lambda key: counts[key])
    if counts[best] == 0:
        return "other"
    total = sum(counts.values())
    if counts[best] * 3 < total:
        return "other"
    return best


def units_hint(text: str) -> str:
    """``imperial``/``metric``/``mixed``/``unresolved`` from unit tokens only."""

    lowered = (text or "").lower()
    imperial = sum(lowered.count(token) for token in IMPERIAL_UNIT_TOKENS)
    metric = sum(lowered.count(token) for token in METRIC_UNIT_TOKENS)
    if imperial and metric:
        return "mixed"
    if imperial > metric:
        return "imperial"
    if metric:
        return "metric"
    return "unresolved"


def producer_class(producer: str, creator: str = "") -> str:
    """A producer-string class; the raw string is never published."""

    combined = f"{producer or ''} {creator or ''}".lower()
    for name, needles in PRODUCER_CLASSES:
        if any(needle in combined for needle in needles):
            return name
    if not combined.strip():
        return "none"
    return "other"


_NUMBER_RE = re.compile(r"\b\d+[.,]?\d*\b")


def classify_sheet_title(title: str) -> str:
    """The fixed keyword discipline label; explicitly unverified."""

    lowered = (title or "").lower()
    if not lowered.strip():
        return NOT_A_DRAWING
    for label, needles in DISCIPLINE_KEYWORDS:
        if any(needle in lowered for needle in needles):
            return label
    # A numeric title or a plain text title with no keywords is "other" when it
    # looks like a drawing page, and "not_a_drawing" when it has no number-like
    # token and no discipline keyword at all (a report or specification page).
    if not _NUMBER_RE.search(lowered) and len(lowered.split()) > 25:
        return NOT_A_DRAWING
    return OTHER_DISCIPLINE


@dataclass(frozen=True)
class FileRecord:
    family: str
    cid: str
    url: str
    final_url: str
    path: str
    bytes: int
    sha256: str
    downloaded_at: str
    status: str
    error_class: str | None = None


def manifest_public(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The publishable manifest fields: counts and class names only."""

    return {
        "families": sorted({str(item["family"]) for item in records}),
        "files": len(records),
        "bytes": sum(int(item.get("bytes") or 0) for item in records),
        "errors": sum(1 for item in records if item.get("error_class")),
    }


def check_limits(
    files: int,
    total_bytes: int,
    next_bytes: int,
    families: int,
) -> str | None:
    """The acquisition limit gate; returns a refusal class or ``None``."""

    if families > MAX_FAMILIES:
        return "family_limit"
    if files >= MAX_FILES:
        return "file_limit"
    if next_bytes > MAX_FILE_BYTES:
        return "file_too_large"
    if total_bytes + next_bytes > MAX_TOTAL_BYTES:
        return "byte_limit"
    return None


_FORBIDDEN_PUBLIC_PATTERNS = (
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"\.pdf\b", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\"),
    re.compile(r"\.is/", re.IGNORECASE),
)


def privacy_scan(value: Any) -> dict[str, int]:
    """Count forbidden shapes (URLs, file names, paths) in a public payload."""

    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    counts: Counter = Counter()
    for pattern in _FORBIDDEN_PUBLIC_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            counts[pattern.pattern] = len(matches)
    return dict(counts)


# ---------------------------------------------------------------------------
# Acquisition
# ---------------------------------------------------------------------------


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


class _Robots:
    def __init__(self) -> None:
        self._cache: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def allowed(self, url: str) -> bool:
        parsed = urllib.parse.urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._cache:
            parser = urllib.robotparser.RobotFileParser()
            parser.set_url(f"{origin}/robots.txt")
            try:
                parser.read()
            except Exception:  # noqa: BLE001 - unreachable robots is not a block
                parser = None
            self._cache[origin] = parser
        parser = self._cache[origin]
        if parser is None:
            return True
        try:
            return parser.can_fetch(USER_AGENT, url)
        except Exception:  # noqa: BLE001
            return True


class _Throttle:
    def __init__(self, interval: float = REQUEST_INTERVAL_S) -> None:
        self.interval = interval
        self._last = 0.0

    def wait(self) -> None:
        elapsed = time.monotonic() - self._last
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self._last = time.monotonic()


def _fetch(url: str, timeout: int = 60) -> tuple[int, str, int, bytes | None]:
    """``(status, content_type, declared_bytes, body)`` for one GET."""

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        status = int(getattr(response, "status", 200))
        content_type = str(response.headers.get("Content-Type") or "")
        length = int(response.headers.get("Content-Length") or 0)
        body = response.read() if status == 200 else None
        return status, content_type, length, body


def _directory_links(url: str, robots: _Robots, throttle: _Throttle) -> list[str]:
    """One link hop on a listed same-domain directory page: PDF links only."""

    origin = urllib.parse.urlsplit(url)
    if not robots.allowed(url):
        return []
    throttle.wait()
    try:
        status, content_type, _length, body = _fetch(url)
    except Exception:  # noqa: BLE001
        return []
    if status != 200 or body is None or "html" not in content_type.lower():
        return []
    text = body.decode("utf-8", errors="replace")
    links: list[str] = []
    for match in re.findall(r'href=["\']([^"\']+)["\']', text, flags=re.IGNORECASE):
        absolute = urllib.parse.urljoin(url, match)
        parsed = urllib.parse.urlsplit(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower() != origin.netloc.lower():
            continue
        if not parsed.path.lower().endswith(".pdf"):
            continue
        if absolute not in links:
            links.append(absolute)
    return links


def acquire(
    manifest_path: Path = PRIVATE_MANIFEST,
    intake_root: Path = INTAKE_ROOT,
) -> dict[str, Any]:
    """Download the authorised candidates within the hard limits."""

    existing = _load_json(manifest_path, {"files": []})
    records: list[dict[str, Any]] = list(
        {str(item["cid"]): item for item in (existing.get("files") or [])}.values()
    )
    by_cid = {str(item["cid"]): item for item in records}
    robots = _Robots()
    throttle = _Throttle()
    downloaded = 0
    skipped = 0
    errors = 0
    refused = 0

    for spec in CANDIDATES:
        family = str(spec["family"])
        family_dir = intake_root / family
        family_dir.mkdir(parents=True, exist_ok=True)
        candidates: list[tuple[str, str]] = list(spec["candidates"])
        if spec.get("directory"):
            links = _directory_links(str(spec["directory"]), robots, throttle)
            cap = int(spec.get("directory_cap") or 5)
            for index, link in enumerate(links[:cap], start=1):
                candidates.append((f"{family}-dir{index}", link))
        for cid, url in candidates:
            if cid in by_cid and by_cid[cid].get("status") == "downloaded":
                target = Path(by_cid[cid]["path"])
                if target.exists() and sha256_file(target) == by_cid[cid]["sha256"]:
                    skipped += 1
                    continue
            if cid in by_cid and by_cid[cid].get("status") in (
                "refused",
                "not_pdf",
                "robots_disallow",
                "http_error",
                "unreachable",
            ):
                # A terminal outcome is not retried: no repeat transfer of a
                # file already known to be over a limit, gated or absent.
                skipped += 1
                continue
            families_seen = len(
                {
                    str(item["family"])
                    for item in records
                    if item.get("status") == "downloaded"
                }
                | {family}
            )
            gate = check_limits(
                files=len(records),
                total_bytes=sum(int(item.get("bytes") or 0) for item in records),
                next_bytes=0,
                families=families_seen,
            )
            if gate in ("family_limit", "file_limit"):
                refused += 1
                continue
            if not robots.allowed(url):
                record = _record(family, cid, url, url, "", 0, "", "robots_disallow", "robots_disallow")
                _upsert(records, record)
                by_cid[cid] = record
                refused += 1
                continue
            throttle.wait()
            try:
                status, content_type, declared, body = _fetch(url)
            except urllib.error.HTTPError as exc:
                code = int(getattr(exc, "code", 0) or 0)
                record = _record(
                    family, cid, url, url, "", 0, "", "http_error", f"http_{code}"
                )
                _upsert(records, record)
                by_cid[cid] = record
                errors += 1
                continue
            except Exception as exc:  # noqa: BLE001 - network/proxy refusal
                record = _record(
                    family, cid, url, url, "", 0, "", "unreachable", type(exc).__name__
                )
                _upsert(records, record)
                by_cid[cid] = record
                errors += 1
                continue
            if status != 200 or body is None:
                record = _record(
                    family, cid, url, url, "", 0, "", "http_error", f"http_{status}"
                )
                _upsert(records, record)
                by_cid[cid] = record
                errors += 1
                continue
            if "pdf" not in content_type.lower() and not body[:5].startswith(b"%PDF"):
                record = _record(
                    family, cid, url, url, "", len(body), hashlib.sha256(body).hexdigest(),
                    "not_pdf", "content_type_not_pdf",
                )
                _upsert(records, record)
                by_cid[cid] = record
                refused += 1
                continue
            gate = check_limits(
                files=len(records),
                total_bytes=sum(int(item.get("bytes") or 0) for item in records),
                next_bytes=len(body),
                families=len(
                    {
                        str(item["family"])
                        for item in records
                        if item.get("status") == "downloaded"
                    }
                    | {family}
                ),
            )
            if gate:
                record = _record(
                    family, cid, url, url, "", len(body), hashlib.sha256(body).hexdigest(),
                    "refused", gate,
                )
                _upsert(records, record)
                by_cid[cid] = record
                refused += 1
                continue
            target = family_dir / f"pdf-{sum(1 for item in records if item['family'] == family) + 1:02d}.pdf"
            target.write_bytes(body)
            digest = hashlib.sha256(body).hexdigest()
            record = _record(
                family, cid, url, url, str(target), len(body), digest, "downloaded", None
            )
            record["original_name"] = urllib.parse.unquote(
                urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]
            )
            _upsert(records, record)
            by_cid[cid] = record
            downloaded += 1

    payload = {
        "phase": PHASE,
        "note": (
            "PRIVATE manifest: URLs, original file names and per-file detail. "
            "Never published. Published artefacts carry counts and class names only."
        ),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": list({str(item["cid"]): item for item in records}.values()),
    }
    _write_json(manifest_path, payload)
    unique = payload["files"]
    return {
        "downloaded": downloaded,
        "skipped_existing": skipped,
        "errors": errors,
        "refused_or_gated": refused,
        "files": len(unique),
        "families": len(
            {str(item["family"]) for item in unique if item.get("status") == "downloaded"}
        ),
        "bytes": sum(int(item.get("bytes") or 0) for item in unique),
    }


def _upsert(records: list[dict[str, Any]], record: dict[str, Any]) -> None:
    """Keep exactly one record per candidate id (latest outcome wins)."""

    cid = str(record["cid"])
    for index, item in enumerate(records):
        if str(item.get("cid")) == cid:
            records[index] = record
            return
    records.append(record)


def _record(
    family: str,
    cid: str,
    url: str,
    final_url: str,
    path: str,
    size: int,
    digest: str,
    status: str,
    error_class: str | None,
) -> dict[str, Any]:
    return {
        "family": family,
        "cid": cid,
        "url": url,
        "final_url": final_url,
        "path": path,
        "bytes": int(size),
        "sha256": digest,
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "error_class": error_class,
    }


# ---------------------------------------------------------------------------
# Characterisation (public counts)
# ---------------------------------------------------------------------------


def _open_pdf(path: Path):
    import fitz  # PyMuPDF

    return fitz.open(str(path))


def characterise_pdf(path: Path) -> dict[str, Any]:
    """Per-file public counts; no text, title, name or value leaves this call."""

    counts: dict[str, Any] = {
        "readable": False,
        "pages": 0,
        "native_pages": 0,
        "raster_pages": 0,
        "rotation_pages": 0,
        "single_sheet": True,
        "page_size_classes": {},
        "orientation": {"portrait": 0, "landscape": 0, "square": 0},
        "language": {},
        "units": {},
        "keywords": {},
    }
    try:
        document = _open_pdf(path)
    except Exception:  # noqa: BLE001 - a broken PDF is a recorded class
        return counts
    try:
        counts["readable"] = True
        counts["pages"] = int(document.page_count)
        counts["single_sheet"] = int(document.page_count) == 1
        sizes: Counter = Counter()
        language: Counter = Counter()
        units: Counter = Counter()
        keywords: Counter = Counter()
        for page in document:
            text = page.get_text("text") or ""
            if classify_raster_page(text) == "native_text":
                counts["native_pages"] += 1
            else:
                counts["raster_pages"] += 1
            rect = page.rect
            sizes[page_size_class(rect.width, rect.height)] += 1
            if rect.width > rect.height + 1:
                counts["orientation"]["landscape"] += 1
            elif rect.height > rect.width + 1:
                counts["orientation"]["portrait"] += 1
            else:
                counts["orientation"]["square"] += 1
            if int(page.rotation or 0) % 360:
                counts["rotation_pages"] += 1
            language[language_hint(text)] += 1
            units[units_hint(text)] += 1
            # Sheet-title keywords are counted on the first 120 native text
            # characters of the page only (a title, not the body).
            head = " ".join(text.split())[:120]
            label = classify_sheet_title(head)
            keywords[label] += 1
        counts["page_size_classes"] = dict(sizes)
        counts["language"] = dict(language)
        counts["units"] = dict(units)
        counts["keywords"] = dict(keywords)
        producer = str(document.metadata.get("producer") or "")
        creator = str(document.metadata.get("creator") or "")
        counts["producer_class"] = producer_class(producer, creator)
        counts["metadata_present"] = bool(producer or creator)
    finally:
        document.close()
    return counts


def characterise(manifest_path: Path = PRIVATE_MANIFEST) -> dict[str, Any]:
    manifest = _load_json(manifest_path, {"files": []})
    families: dict[str, dict[str, Any]] = {}
    for record in manifest.get("files") or []:
        if record.get("status") != "downloaded":
            continue
        family = str(record["family"])
        path = Path(str(record["path"]))
        detail = characterise_pdf(path)
        bucket = families.setdefault(
            family,
            {
                "files": 0,
                "bytes": 0,
                "pages": 0,
                "native_pages": 0,
                "raster_pages": 0,
                "rotation_pages": 0,
                "multi_sheet_files": 0,
                "single_sheet_files": 0,
                "page_size_classes": Counter(),
                "orientation": Counter(),
                "language": Counter(),
                "units": Counter(),
                "keywords": Counter(),
                "producer_classes": Counter(),
                "unreadable_files": 0,
            },
        )
        bucket["files"] += 1
        bucket["bytes"] += int(record.get("bytes") or 0)
        if not detail["readable"]:
            bucket["unreadable_files"] += 1
            continue
        bucket["pages"] += detail["pages"]
        bucket["native_pages"] += detail["native_pages"]
        bucket["raster_pages"] += detail["raster_pages"]
        bucket["rotation_pages"] += detail["rotation_pages"]
        bucket["page_size_classes"].update(detail["page_size_classes"])
        bucket["orientation"].update(detail["orientation"])
        bucket["language"].update(detail["language"])
        bucket["units"].update(detail["units"])
        bucket["keywords"].update(detail["keywords"])
        bucket["producer_classes"][detail.get("producer_class") or "none"] += 1
        if detail["single_sheet"]:
            bucket["single_sheet_files"] += 1
        else:
            bucket["multi_sheet_files"] += 1
    published = {
        family: {
            key: (dict(value) if isinstance(value, Counter) else value)
            for key, value in bucket.items()
        }
        for family, bucket in sorted(families.items())
    }
    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": "Public counts and class names only; no text, name or URL.",
        "families": published,
        "privacy": privacy_scan(published),
    }
    _write_json(CHARACTERISTICS, payload)
    return payload


def write_intake_manifest(characteristics: Mapping[str, Any], intake_manifest: Path) -> None:
    """``INTAKE_MANIFEST.md``: family code, discipline label, producer code,
    source domain, format class, pages, bytes. No file names, no URL paths."""

    families = characteristics.get("families") or {}
    producers: dict[str, str] = {}
    domain_by_family = _family_domains()
    lines = [
        "# Intake manifest — EV-8A blind corpus (counts only)",
        "",
        "Acquired 2026-11-13 under the owner's limited-download authorisation"
        " (private local testing only; raw PDFs are never committed).",
        "Producer is a code assigned to a distinct PDF producer-string class per"
        " domain; discipline is the fixed keyword label (unverified).",
        "No file names, no individual URLs, no drawing text.",
        "",
        "| Family | Discipline label | Producer | Source domain | Format | Pages | Bytes |",
        "|---|---|---|---|---|---|---|",
    ]
    for family, bucket in sorted(families.items()):
        producer_class_name = max(
            (bucket.get("producer_classes") or {"none": 1}).items(),
            key=lambda pair: (int(pair[1]), pair[0]),
        )[0]
        if producer_class_name not in producers:
            producers[producer_class_name] = f"P{len(producers) + 1}"
        format_class = (
            "native_text"
            if int(bucket.get("raster_pages") or 0) == 0
            else ("raster" if int(bucket.get("native_pages") or 0) == 0 else "mixed")
        )
        lines.append(
            "| {family} | {discipline} | {producer} | {domain} | {format} | {pages} | {bytes} |".format(
                family=family,
                discipline=_family_hint(family),
                producer=producers[producer_class_name],
                domain=domain_by_family.get(family, "other"),
                format=format_class,
                pages=int(bucket.get("pages") or 0),
                bytes=int(bucket.get("bytes") or 0),
            )
        )
    lines.append("")
    intake_manifest.parent.mkdir(parents=True, exist_ok=True)
    intake_manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _family_hint(family: str) -> str:
    for spec in CANDIDATES:
        if spec["family"] == family:
            return str(spec.get("discipline_hint") or "other")
    return "other"


def _family_domains() -> dict[str, str]:
    out: dict[str, str] = {}
    for spec in CANDIDATES:
        urls = [url for _cid, url in spec.get("candidates") or ()]
        if spec.get("directory"):
            urls.append(str(spec["directory"]))
        domains = sorted({urllib.parse.urlsplit(url).netloc.lower() for url in urls})
        generic = {
            "fundur.reykjavik.is": "reykjavik.is",
            "www.gardabaer.is": "gardabaer.is",
        }
        mapped = [generic.get(domain, domain) for domain in domains]
        out[str(spec["family"])] = ", ".join(sorted(set(mapped)))
    return out


# ---------------------------------------------------------------------------
# Production run
# ---------------------------------------------------------------------------


class _PeakMemory:
    """Sample PeakWorkingSetSize of a child process (Windows, ctypes only)."""

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010

    class _PMC(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.wintypes.DWORD),
            ("PageFaultCount", ctypes.wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.peak = 0
        self._kernel32 = ctypes.windll.kernel32
        self._psapi = ctypes.windll.psapi

    def sample(self) -> None:
        handle = self._kernel32.OpenProcess(
            self.PROCESS_QUERY_INFORMATION | self.PROCESS_VM_READ, False, self.pid
        )
        if not handle:
            return
        try:
            counters = self._PMC()
            counters.cb = ctypes.sizeof(self._PMC)
            if self._psapi.GetProcessMemoryInfo(
                handle, ctypes.byref(counters), counters.cb
            ):
                self.peak = max(self.peak, int(counters.PeakWorkingSetSize))
        finally:
            self._kernel32.CloseHandle(handle)


def _bridge_call(args: Sequence[str], timeout: int) -> dict[str, Any]:
    env = os.environ.copy()
    env.pop("BIM_V2_DEV", None)
    env.pop("BIM_V2_QUALIFICATION_ROOT", None)
    env["PYTHONIOENCODING"] = "utf-8"
    started = time.monotonic()
    log_dir = TEMP_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{int(time.time() * 1000)}-{abs(hash(tuple(args))) % 100000}"
    out_path = log_dir / f"{stem}.out"
    err_path = log_dir / f"{stem}.err"
    with out_path.open("wb") as out_handle, err_path.open("wb") as err_handle:
        process = subprocess.Popen(
            [sys.executable, str(BRIDGE), *args],
            cwd=str(REPO_ROOT),
            stdout=out_handle,
            stderr=err_handle,
            stdin=subprocess.DEVNULL,
            env=env,
        )
        peak = _PeakMemory(process.pid)
        timed_out = False
        while process.poll() is None:
            peak.sample()
            if time.monotonic() - started > timeout:
                process.kill()
                timed_out = True
                break
            time.sleep(0.15)
        process.wait()
    stdout = out_path.read_text(encoding="utf-8", errors="replace")
    stderr = err_path.read_text(encoding="utf-8", errors="replace")
    return {
        "returncode": -1 if timed_out else int(process.returncode or 0),
        "stdout": stdout,
        "stderr": stderr,
        "seconds": round(time.monotonic() - started, 3),
        "peak_working_set": peak.peak,
        "error_class": "timeout" if timed_out else None,
    }


def _last_json(stdout: str) -> dict[str, Any] | None:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    return None


def _safe_name(name: str, fallback: str) -> str:
    """A filesystem-safe copy of the original file name (private, on disk only).

    The production pipeline reads the file name as identity evidence, so the
    blind run must see the REAL file name. Names live outside the repository
    and are never printed or published.
    """

    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    cleaned = cleaned.strip(". ")
    if not cleaned:
        cleaned = fallback
    if len(cleaned) > 150:
        stem, dot, suffix = cleaned.rpartition(".")
        cleaned = (stem[:140] + dot + suffix) if dot else cleaned[:150]
    return cleaned


def restore_original_names(manifest_path: Path = PRIVATE_MANIFEST) -> dict[str, int]:
    """Give every downloaded PDF its original file name before the blind run."""

    manifest = _load_json(manifest_path, {"files": []})
    renamed = 0
    kept = 0
    for record in manifest.get("files") or []:
        if record.get("status") != "downloaded":
            continue
        current = Path(str(record.get("path") or ""))
        original = str(record.get("original_name") or "")
        if not current.exists():
            continue
        target = current.parent / _safe_name(original, current.name)
        if target.name == current.name:
            kept += 1
            continue
        if target.exists() and target.resolve() != current.resolve():
            stem, dot, suffix = target.name.rpartition(".")
            index = 2
            while target.exists():
                target = current.parent / (
                    f"{stem}-{index}.{suffix}" if dot else f"{target.name}-{index}"
                )
                index += 1
        current.rename(target)
        record["path"] = str(target)
        renamed += 1
    _write_json(manifest_path, manifest)
    return {"renamed": renamed, "kept": kept}


def run_pipeline(
    manifest_path: Path = PRIVATE_MANIFEST,
    run_state_path: Path = RUN_STATE,
    timeout_s: int = 1800,
) -> dict[str, Any]:
    """Run scan + extract + index + detect per family into disposable roots."""

    restore_original_names(manifest_path)
    manifest = _load_json(manifest_path, {"files": []})
    state: dict[str, Any] = _load_json(run_state_path, {"families": {}})
    families: dict[str, Any] = dict(state.get("families") or {})
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in manifest.get("files") or []:
        if record.get("status") != "downloaded":
            continue
        by_family[str(record["family"])].append(record)
    for family, records in sorted(by_family.items()):
        previous = families.get(family) or {}
        if previous.get("status") == "completed":
            continue
        source_root = INTAKE_ROOT / family
        data_root = TEMP_ROOT / "roots" / family / "data"
        data_root.mkdir(parents=True, exist_ok=True)
        entry: dict[str, Any] = {
            "family": family,
            "source_root": str(source_root),
            "data_root": str(data_root),
            "status": "running",
            "stages": {},
            "error_class": None,
        }
        scan = _bridge_call(
            ["scan", "--data-dir", str(data_root), "--source", str(source_root)],
            timeout=timeout_s,
        )
        entry["stages"]["scan"] = {
            key: scan[key] for key in ("returncode", "seconds", "peak_working_set", "error_class")
        }
        families[family] = entry
        _write_json(run_state_path, {"phase": PHASE, "families": families})
        payload = _last_json(scan["stdout"])
        run_id = None
        if payload and payload.get("ok"):
            run_id = (payload.get("data") or {}).get("run_id")
        if scan["returncode"] != 0 or not run_id:
            entry["status"] = "failed"
            entry["error_class"] = scan["error_class"] or f"scan_exit_{scan['returncode']}"
            families[family] = entry
            _write_json(run_state_path, {"phase": PHASE, "families": families})
            continue
        entry["run_id"] = str(run_id)
        failed = False
        for step in ("extract", "index", "detect"):
            stage = _bridge_call(
                [
                    "pipeline",
                    "--data-dir",
                    str(data_root),
                    "--run-id",
                    str(run_id),
                    "--step",
                    step,
                    "--native-dimension-comparison",
                ],
                timeout=timeout_s,
            )
            entry["stages"][step] = {
                key: stage[key]
                for key in ("returncode", "seconds", "peak_working_set", "error_class")
            }
            families[family] = entry
            _write_json(run_state_path, {"phase": PHASE, "families": families})
            if stage["returncode"] != 0:
                entry["status"] = "failed_with_errors"
                entry["error_class"] = stage["error_class"] or f"{step}_exit_{stage['returncode']}"
                failed = True
                break
        if not failed:
            entry["status"] = "completed"
        families[family] = entry
        _write_json(run_state_path, {"phase": PHASE, "families": families})
    return {
        "families": len(families),
        "completed": sum(1 for item in families.values() if item.get("status") == "completed"),
        "failed": sum(1 for item in families.values() if item.get("status") != "completed"),
    }


# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(data_root) / DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def _latest_detection(conn: sqlite3.Connection, run_id: str) -> str | None:
    row = conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row[0]) if row else None


def identity_rates(data_root: Path) -> dict[str, int]:
    """Title-block extraction rate per drawing page (counts only)."""

    out = {
        "drawing_pages": 0,
        "with_drawing_number": 0,
        "with_titleblock_number": 0,
        "with_title": 0,
        "with_revision": 0,
        "with_project_number": 0,
        "with_any_identity": 0,
        "identifier_sources": {},
    }
    sources: Counter = Counter()
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return out
        pages = [
            str(row[0])
            for row in conn.execute(
                "SELECT page_uid FROM run_pages WHERE run_id = ?", (run_id,)
            )
        ]
        out["drawing_pages"] = len(pages)
        identities = {
            str(row["page_uid"]): row
            for row in conn.execute(
                "SELECT page_uid, normalized_identifier, drawing_title, revision_issue, "
                "titleblock_identifier, identifier_source FROM drawing_identities "
                "WHERE run_id = ?",
                (run_id,),
            )
        }
        project_pages = {
            str(row[0])
            for row in conn.execute(
                "SELECT DISTINCT page_uid FROM titleblock_fields WHERE run_id = ? "
                "AND field_key IN ('project_number', 'project_no') "
                "AND field_value IS NOT NULL AND TRIM(field_value) <> ''",
                (run_id,),
            )
        }
        for page in pages:
            row = identities.get(page)
            if row is None:
                continue
            if str(row["normalized_identifier"] or "").strip():
                out["with_drawing_number"] += 1
            if str(row["titleblock_identifier"] or "").strip():
                out["with_titleblock_number"] += 1
            sources[str(row["identifier_source"] or "none")] += 1
            if str(row["drawing_title"] or "").strip():
                out["with_title"] += 1
            if str(row["revision_issue"] or "").strip():
                out["with_revision"] += 1
            if page in project_pages:
                out["with_project_number"] += 1
            if str(row["normalized_identifier"] or "").strip() or str(
                row["drawing_title"] or ""
            ).strip():
                out["with_any_identity"] += 1
        out["identifier_sources"] = dict(sorted(sources.items()))
    finally:
        conn.close()
    return out


def findings_census(data_root: Path) -> dict[str, Any]:
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return {"available": False}
        detection_id = _latest_detection(conn, run_id)
        sql = (
            "SELECT rule_id, severity, review_status, category FROM findings "
            "WHERE run_id = ?"
        )
        args: list[Any] = [run_id]
        if detection_id is not None:
            sql += " AND last_seen_detection_id = ?"
            args.append(detection_id)
        rows = [dict(row) for row in conn.execute(sql, args)]
        by_rule: Counter = Counter()
        by_severity: Counter = Counter()
        by_category: Counter = Counter()
        by_status: Counter = Counter()
        for row in rows:
            by_rule[str(row["rule_id"])] += 1
            by_severity[str(row["severity"])] += 1
            by_category[str(row["category"] or "")] += 1
            by_status[str(row["review_status"])] += 1
        return {
            "available": True,
            "run_id": run_id,
            "detection_id": detection_id,
            "findings": len(rows),
            "by_rule": dict(sorted(by_rule.items())),
            "by_severity": dict(sorted(by_severity.items())),
            "by_category": dict(sorted(by_category.items())),
            "by_review_status": dict(sorted(by_status.items())),
        }
    finally:
        conn.close()


def coverage_census(data_root: Path) -> dict[str, Any]:
    """Rule coverage: clean-but-unexamined and 'could not check' pairs."""

    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return {"available": False}
        detection_id = _latest_detection(conn, run_id)
        if detection_id is None:
            return {"available": False}
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT rule_id, outcome, records_examined, records_applicable, reason "
                "FROM rule_evaluations WHERE detection_id = ? AND run_id = ?",
                (detection_id, run_id),
            )
        ]
        clean_examined_zero = 0
        could_not_check = 0
        pairs = 0
        outcomes: Counter = Counter()
        by_rule: dict[str, Counter] = defaultdict(Counter)
        for row in rows:
            pairs += 1
            outcome = str(row["outcome"] or "")
            outcomes[outcome] += 1
            examined = int(row["records_examined"] or 0)
            applicable = int(row["records_applicable"] or 0)
            bucket = by_rule[str(row["rule_id"])]
            bucket[outcome] += 1
            bucket["examined"] += examined
            bucket["applicable"] += applicable
            if outcome == "evaluated_clean" and examined == 0:
                clean_examined_zero += 1
            if outcome in (
                "insufficient_evidence",
                "deferred_visual",
                "deferred",
                "skipped",
                "not_checked",
            ):
                could_not_check += 1
        return {
            "available": True,
            "pairs": pairs,
            "clean_but_examined_zero": clean_examined_zero,
            "could_not_check": could_not_check,
            "outcomes": dict(sorted(outcomes.items())),
            "by_rule": {rule: dict(sorted(counter.items())) for rule, counter in sorted(by_rule.items())},
        }
    finally:
        conn.close()


def role_census(data_root: Path) -> dict[str, Any]:
    """Persisted page-role and view-class distribution (class names only)."""

    out: dict[str, Any] = {"page_roles": {}, "view_scope_kinds": {}, "annotation_kinds": {}}
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return out
        page_roles: Counter = Counter()
        view_kinds: Counter = Counter()
        kinds: Counter = Counter()
        tables = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "drawing_views" in tables:
            for row in conn.execute(
                "SELECT scope, evidence_json FROM drawing_views WHERE run_id = ?",
                (run_id,),
            ):
                evidence = _as_object(row["evidence_json"])
                kind = str(evidence.get("scope_kind") or row["scope"] or "unknown")
                view_kinds[kind] += 1
        if "dimension_annotations" in tables:
            for row in conn.execute(
                "SELECT annotation_kind, evidence_json FROM dimension_annotations "
                "WHERE run_id = ?",
                (run_id,),
            ):
                kinds[str(row["annotation_kind"] or "unknown")] += 1
                evidence = _as_object(row["evidence_json"])
                page_roles[str(evidence.get("page_role") or "not_persisted")] += 1
        out["page_roles"] = dict(sorted(page_roles.items()))
        out["view_scope_kinds"] = dict(sorted(view_kinds.items()))
        out["annotation_kinds"] = dict(sorted(kinds.items()))
    finally:
        conn.close()
    return out


def _as_object(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    if not isinstance(value, str) or not value.strip():
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return dict(parsed) if isinstance(parsed, Mapping) else {}


def funnel_counts(data_root: Path) -> dict[str, Any]:
    """The EV-6A funnel stage counts for one family (helpers reused)."""

    import ev6a_checkability_funnel as ev6a

    entry = {"data_root": str(data_root)}
    data = ev6a.load_family("intake", entry)
    if not data.available:
        return {"available": False}
    funnel = ev6a.funnel_family(data, counterfactual_sub_reason="")
    return {
        "available": True,
        "annotations": int(funnel.annotations),
        "stages": {stage: int(funnel.stages.get(stage, 0)) for stage in ev6a.STAGES},
        "sub_reasons": {
            name: int(count) for name, count in sorted(funnel.sub_reasons.items())
        },
        "chains": int(funnel.chains),
    }


def _baseline(data_root: Path) -> dict[str, Any]:
    return {
        "identity": identity_rates(data_root),
        "findings": findings_census(data_root),
        "coverage": coverage_census(data_root),
        "roles": role_census(data_root),
        "funnel": funnel_counts(data_root),
    }


def census(
    run_state_path: Path = RUN_STATE,
    out_path: Path | None = None,
) -> dict[str, Any]:
    state = _load_json(run_state_path, {"families": {}})
    public_characteristics = _load_json(CHARACTERISTICS, {"families": {}}).get(
        "families", {}
    )
    families: dict[str, Any] = {}
    for family, entry in sorted((state.get("families") or {}).items()):
        if entry.get("status") != "completed":
            families[family] = {
                "available": False,
                "status": entry.get("status"),
                "error_class": entry.get("error_class"),
            }
            continue
        data_root = Path(str(entry["data_root"]))
        payload = {
            "available": True,
            "status": entry.get("status"),
            "stages": entry.get("stages") or {},
            "run_id": entry.get("run_id"),
        }
        payload.update(_baseline(data_root))
        payload["characteristics"] = public_characteristics.get(family) or {}
        families[family] = payload

    baseline = _baseline_comparison()
    negatives: dict[str, Any] = {}
    for spec in CANDIDATES:
        if str(spec.get("kind")) != "text_negative":
            continue
        family = str(spec["family"])
        item = families.get(family) or {}
        findings = (item.get("findings") or {}) if item.get("available") else {}
        negatives[family] = {
            "declared": "text_negative",
            "findings": int(findings.get("findings") or 0),
            "by_rule": findings.get("by_rule") or {},
        }
    text_like = [
        family
        for family, item in sorted(families.items())
        if item.get("available")
        and int((item.get("funnel") or {}).get("annotations") or 0) == 0
    ]
    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, family codes, producer class names, rule ids and class names "
            "only. No drawing text, title, identifier, file name, URL, printed "
            "value or coordinate is stored."
        ),
        "method": {
            "pipeline": (
                "bridge scan + pipeline extract/index/detect with "
                "--native-dimension-comparison; no OCR, no provider, no tuning"
            ),
            "identity": (
                "drawing_identities normalized_identifier / drawing_title / "
                "revision_issue non-empty, and titleblock_fields project_number, "
                "per run page"
            ),
            "funnel": "ev6a_checkability_funnel helpers imported, not copied",
            "findings": "current detection run only; review status counted as stored",
            "coverage": (
                "rule_evaluations of the latest detection: pairs with a clean "
                "outcome and records_examined = 0, and pairs whose outcome is a "
                "could-not-check class"
            ),
            "negatives": (
                "families whose acquired files are typed text_negative; any "
                "drawing-rule finding on them is counted"
            ),
        },
        "families": families,
        "baseline_known_families": baseline,
        "non_drawing_negatives": negatives,
        "families_with_zero_dimension_annotations": text_like,
        "privacy": privacy_scan(families),
    }
    if out_path is not None:
        _write_json(out_path, payload)
    return payload


def _baseline_comparison() -> dict[str, Any]:
    """The same metrics for the 10 known native families (read-only)."""

    inventory_path = REPO_ROOT / "snapshots" / "ev0" / "inventory.json"
    out: dict[str, Any] = {"available": False}
    if not inventory_path.exists():
        return out
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    per_family: dict[str, Any] = {}
    totals = Counter()
    for entry in inventory.get("families") or []:
        family = str(entry.get("family") or "")
        data_root = Path(str(entry.get("data_root") or ""))
        if not family or not data_root.exists():
            continue
        try:
            identity = identity_rates(data_root)
            findings = findings_census(data_root)
        except sqlite3.Error:
            continue
        per_family[family] = {
            "identity": identity,
            "findings": int(findings.get("findings") or 0) if findings.get("available") else 0,
        }
        for key, value in identity.items():
            if isinstance(value, int):
                totals[key] += value
        totals["findings"] += int(findings.get("findings") or 0) if findings.get("available") else 0
    return {
        "available": bool(per_family),
        "families": len(per_family),
        "totals": dict(totals),
        "per_family": per_family,
    }


# ---------------------------------------------------------------------------
# Reviewer overlays (private; EV-6B/EV-7A renderer reused)
# ---------------------------------------------------------------------------


def overlays(
    run_state_path: Path = RUN_STATE,
    index_path: Path = OVERLAY_INDEX,
) -> dict[str, Any]:
    """Private reviewer overlays: up to 8 findings + 6+6 readings per family.

    Same renderer and frame guard as EV-6B/EV-7A for findings. Dimension
    readings are rendered from their persisted text box with the stored-frame
    guard; nothing is judged and no image is described.
    """

    import fitz

    import ev6b_overlay_samples as ev6b
    import ev7a_findings_samples as ev7a
    from bim_engine.extraction import PageCoordinateFrame

    state = _load_json(run_state_path, {"families": {}})
    output_dir = TEMP_ROOT / "overlays"
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    index: dict[str, Any] = {
        "phase": PHASE,
        "note": (
            "PRIVATE reviewer index: findings, reading classes and image names "
            "only. No drawing text, value, title or identifier is stored."
        ),
        "families": {},
    }
    total_images = 0
    for family, entry in sorted((state.get("families") or {}).items()):
        if entry.get("status") != "completed":
            continue
        data = ev7a.load_family(family, {"data_root": entry["data_root"]})
        if not data.available:
            index["families"][family] = {"available": False}
            continue
        records = list(data.signals)
        by_signal: dict[str, list[Any]] = defaultdict(list)
        for record in records:
            by_signal[record.signal].append(record)
        selected: list[Any] = []
        for signal in sorted(by_signal):
            items = sorted(
                by_signal[signal],
                key=lambda item: ev7a.selection_hash(ev7a.SELECTION_SEED, family, item.key),
            )
            if len(items) <= 5:
                selected.extend(items)
            else:
                selected.extend(items[:8])
        samples: list[dict[str, Any]] = []
        opener = ev7a.PageOpener(data)
        with opener:
            for counter, record in enumerate(selected, start=1):
                record.sample_id = f"{family}-F-{counter:02d}"
                status, failure = ev7a.guard_record(opener, record)
                paths, render_status, render_failure = ev7a.render_record(
                    opener, record, images_dir
                )
                total_images += len(paths)
                samples.append(
                    {
                        "kind": "finding",
                        "signal": record.signal,
                        "severity": record.severity,
                        "guard": status or render_status,
                        "guard_failure": failure or render_failure,
                        "images": [Path(path).name for path in paths],
                    }
                )
        readings = _reading_overlays(family, Path(entry["data_root"]), images_dir)
        total_images += readings["images"]
        index["families"][family] = {
            "findings": len(records),
            "sampled_findings": len(samples),
            "samples": samples,
            "readings": readings["records"],
            "reading_images": readings["images"],
            "reading_guard": readings["guard"],
        }
    _write_json(index_path, index)
    return {
        "families": len(index["families"]),
        "sampled_findings": sum(
            int(item.get("sampled_findings") or 0)
            for item in index["families"].values()
            if isinstance(item, Mapping)
        ),
        "images": total_images,
        "index": str(index_path),
    }


def _reading_overlays(
    family: str,
    data_root: Path,
    images_dir: Path,
    per_class: int = 6,
) -> dict[str, Any]:
    """Up to ``per_class`` corroborated and not-a-linear-dimension readings."""

    import fitz

    import ev6b_overlay_samples as ev6b
    from bim_engine.extraction import PageCoordinateFrame

    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return {"records": [], "images": 0, "guard": {}}
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT da.annotation_key, da.annotation_kind, da.text_bbox_json, "
                "da.page_uid, da.evidence_json, rp.page_index, rf.rel_path, "
                "p.rotation, p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1 "
                "FROM dimension_annotations da "
                "JOIN run_pages rp ON rp.page_uid = da.page_uid AND rp.run_id = da.run_id "
                "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                "LEFT JOIN pages p ON p.page_uid = da.page_uid "
                "WHERE da.run_id = ?",
                (run_id,),
            )
        ]
        run = conn.execute(
            "SELECT source_root FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        source_root = Path(str(run["source_root"])) if run and run["source_root"] else None
    finally:
        conn.close()
    if source_root is None:
        return {"records": [], "images": 0, "guard": {}}

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        evidence = _as_object(row.get("evidence_json"))
        corroboration = str(
            _as_object(evidence.get("measurement_corroboration")).get("status") or ""
        )
        kind = str(row.get("annotation_kind") or "")
        if kind != "linear_dimension":
            buckets["not_a_linear_dimension"].append(row)
        elif corroboration == "corroborated":
            buckets["corroborated"].append(row)

    records: list[dict[str, Any]] = []
    guard_counts: Counter = Counter()
    images = 0
    documents: dict[str, Any] = {}
    for class_name, items in sorted(buckets.items()):
        ordered = sorted(items, key=lambda item: str(item["annotation_key"]))[:per_class]
        for item in ordered:
            box = _bbox_from_json(item.get("text_bbox_json"))
            rel_path = str(item["rel_path"])
            try:
                document = documents.get(rel_path)
                if document is None:
                    document = fitz.open(str(source_root / rel_path))
                    documents[rel_path] = document
                page = document[int(item["page_index"])]
            except Exception:  # noqa: BLE001
                guard_counts["source_or_page_missing"] += 1
                records.append(
                    {
                        "class": class_name,
                        "guard": "frame_failed",
                        "guard_failure": "source_or_page_missing",
                        "images": [],
                    }
                )
                continue
            try:
                crop = (
                    float(item["crop_x0"]),
                    float(item["crop_y0"]),
                    float(item["crop_x1"]),
                    float(item["crop_y1"]),
                )
                rotation = int(item["rotation"] or 0)
            except (TypeError, ValueError):
                crop = (0.0, 0.0, float(page.rect.width), float(page.rect.height))
                rotation = 0
            frame = PageCoordinateFrame(
                width=float(crop[2] - crop[0]),
                height=float(crop[3] - crop[1]),
                rotation=rotation,
            )
            words = page.get_text("words")
            if box is not None and not _any_word_in(words, box):
                guard_counts["no_native_text_under_box"] += 1
                records.append(
                    {
                        "class": class_name,
                        "guard": "frame_failed",
                        "guard_failure": "no_native_text_under_box",
                        "images": [],
                    }
                )
                continue
            if box is None:
                display = (0.0, 0.0, float(page.rect.width), float(page.rect.height))
            else:
                margin = 24.0
                x0, y0, x1, y1 = box
                crop_box = (
                    max(0.0, x0 - margin),
                    max(0.0, y0 - margin),
                    min(float(crop[2] - crop[0]), x1 + margin),
                    min(float(crop[3] - crop[1]), y1 + margin),
                )
                display = frame.to_display_box(crop_box)
            image_name = f"{family}-R-{class_name}-{len(records) + 1:02d}.png"
            image_path = images_dir / image_name
            try:
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(2.0, 2.0), clip=fitz.Rect(display), alpha=False
                )
                if ev6b.ink_fraction(pixmap) <= 0.0005:
                    guard_counts["render_blank_frame"] += 1
                    records.append(
                        {
                            "class": class_name,
                            "guard": "frame_failed",
                            "guard_failure": "render_blank_frame",
                            "images": [],
                        }
                    )
                    continue
                pixmap.save(str(image_path))
            except Exception as exc:  # noqa: BLE001 - class name only
                guard_counts[type(exc).__name__] += 1
                records.append(
                    {
                        "class": class_name,
                        "guard": "frame_failed",
                        "guard_failure": type(exc).__name__,
                        "images": [],
                    }
                )
                continue
            images += 1
            guard_counts["frame_ok"] += 1
            records.append(
                {
                    "class": class_name,
                    "guard": "frame_ok",
                    "guard_failure": None,
                    "images": [image_name],
                }
            )
    for document in documents.values():
        try:
            document.close()
        except Exception:  # noqa: BLE001
            pass
    return {"records": records, "images": images, "guard": dict(guard_counts)}


def _bbox_from_json(value: Any) -> tuple[float, float, float, float] | None:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        return tuple(round(float(item), 3) for item in value)  # type: ignore[return-value]
    except (TypeError, ValueError):
        return None


def _any_word_in(words: Sequence[Sequence[Any]], box: Sequence[float]) -> bool:
    x0, y0, x1, y1 = (float(value) for value in box)
    for word in words:
        if len(word) < 5:
            continue
        if float(word[2]) < x0 or float(word[0]) > x1:
            continue
        if float(word[3]) < y0 or float(word[1]) > y1:
            continue
        if str(word[4] or "").strip():
            return True
    return False


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("acquire")
    sub.add_parser("characterise")
    sub.add_parser("run")
    census_parser = sub.add_parser("census")
    census_parser.add_argument("--out", default=None)
    sub.add_parser("overlays")
    args = parser.parse_args(argv)
    if args.command == "acquire":
        print(json.dumps(acquire(), sort_keys=True))
        return 0
    if args.command == "characterise":
        payload = characterise()
        write_intake_manifest(payload, REPO_ROOT / "docs" / "deepseek" / "corpus" / "INTAKE_MANIFEST.md")
        print(json.dumps(
            {
                "families": len(payload["families"]),
                "pages": sum(int(item["pages"]) for item in payload["families"].values()),
                "privacy": payload["privacy"],
            },
            sort_keys=True,
        ))
        return 0
    if args.command == "run":
        print(json.dumps(run_pipeline(), sort_keys=True))
        return 0
    if args.command == "census":
        out_path = Path(args.out) if args.out else None
        payload = census(out_path=out_path)
        print(json.dumps(
            {
                "families": {
                    family: {
                        "available": item.get("available"),
                        "status": item.get("status"),
                        "findings": (item.get("findings") or {}).get("findings"),
                        "pages": (item.get("identity") or {}).get("drawing_pages"),
                    }
                    for family, item in payload["families"].items()
                },
                "privacy": payload["privacy"],
            },
            sort_keys=True,
        ))
        return 0
    if args.command == "overlays":
        print(json.dumps(overlays(), sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())



