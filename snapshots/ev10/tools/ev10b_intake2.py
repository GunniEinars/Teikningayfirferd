"""EV-10B: second blind intake, stage 2 — acquire the approved list and run the
unchanged application on it.

The phase changes no production rule, threshold, schema or version. The tool

1. acquires the owner-approved family list (fifteen families, one project each,
   at most 100 files, 2.5 GB total, 150 MB per file; the authorised hosts only;
   robots.txt honoured; at most one request per second per host; no login, no
   directory enumeration, and an off-host redirect is never followed),
2. characterises every family from public counts only, using the EV-8A helpers,
3. runs the ordinary production pipeline into disposable roots under
   ``%TEMP%\\kilo\\ev10b\\`` (scan, extract, index, detect; no OCR, no
   provider),
4. measures identity extraction, the findings census, coverage honesty, the
   EV-6A dimension funnel, findings on text-only pages, and the pairwise family
   overlap, and
5. writes private reviewer overlays for the OPEN families only.

**Sealed families (hard).** ``i2-f02``, ``i2-f03``, ``i2-f08``, ``i2-f09`` and
``i2-f11`` are SEALED. For them the public result may carry only pages, files,
bytes, text/raster page counts, page-size class counts and the pipeline outcome;
all other measurements are pooled over the sealed group. No page, title, text,
identifier, file name or finding of a sealed family is rendered, printed, listed
or described. The pre-registered floor rule in ``INTAKE2_SOURCES.md`` may seal
further codes after the run; those codes are then pooled as well.

**Privacy (hard).** Standard output and every published artefact carry counts,
family codes, discipline labels, rule ids and class names only. URLs, original
file names, drawing text, titles, drawing numbers, project names, printed values
and coordinates live only in the private manifest under
``%TEMP%\\kilo\\ev10b\\`` and are never published. Raw PDFs live only under
``C:\\Users\\goe\\Build\\drawing-corpus\\intake-2\\`` (outside the repository)
and are never committed.

Usage (from the repository root, system python; PyMuPDF only, no OCR):

    python snapshots/ev10/tools/ev10b_intake2.py acquire
    python snapshots/ev10/tools/ev10b_intake2.py characterise
    python snapshots/ev10/tools/ev10b_intake2.py run
    python snapshots/ev10/tools/ev10b_intake2.py census
    python snapshots/ev10/tools/ev10b_intake2.py overlays
    python snapshots/ev10/tools/ev10b_intake2.py all

Every command is resumable: an accepted download with the same size and SHA-256
is not fetched again, and a completed family run is not repeated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
EV8_TOOLS = REPO_ROOT / "snapshots" / "ev8" / "tools"
if str(EV8_TOOLS) not in sys.path:
    sys.path.insert(0, str(EV8_TOOLS))

#: The EV-8A acquisition/characterisation/pipeline helpers are imported, never
#: copied or edited.
import ev8a_intake as ev8a  # noqa: E402

PHASE = "EV-10B"

INTAKE_ROOT = Path(r"C:\Users\goe\Build\drawing-corpus\intake-2")
TEMP_ROOT = Path(os.environ.get("TEMP", r"C:\Users\goe\AppData\Local\Temp")) / "kilo" / "ev10b"
PRIVATE_MANIFEST = TEMP_ROOT / "private_manifest.json"
CHARACTERISTICS = TEMP_ROOT / "characteristics.json"
RUN_STATE = TEMP_ROOT / "run_state.json"
OVERLAY_INDEX = TEMP_ROOT / "index.json"
RESULTS_PATH = REPO_ROOT / "snapshots" / "ev10" / "results_10b.json"
MANIFEST_PATH = REPO_ROOT / "docs" / "deepseek" / "corpus" / "INTAKE2_MANIFEST.md"
BASELINE_8A = REPO_ROOT / "snapshots" / "ev8" / "results_8a.json"
BASELINE_INVENTORY = REPO_ROOT / "snapshots" / "ev0" / "inventory.json"

DB_FILENAME = ev8a.DB_FILENAME

# ---------------------------------------------------------------------------
# Authorisation envelope (INTAKE2_SOURCES.md, owner answers 2026-11-13/14)
# ---------------------------------------------------------------------------

#: Owner-authorised host sites. ``www.`` is a transport prefix, not a site.
ALLOWED_SITES = frozenset(
    {
        "reykjavik.is",
        "korpuskoli.reykjavik.is",
        "gardabaer.is",
        "ust.is",
        "vegagerdin.is",
        "oa.mo.gov",
    }
)

#: A redirect to any other site is NOT followed.
FORBIDDEN_HOSTS = frozenset(
    {
        "skjalasafn.reykjavik.is",
        "borgarvefsja",
        "tendsign",
        "doffin",
        "mercell",
        "ted",
        "portlavaca.org",
        "portlavaca.gov",
    }
)

MAX_FAMILIES = 15
MAX_FILES = 100
MAX_TOTAL_BYTES = 2_500_000_000
MAX_FILE_BYTES = 150 * 1024 * 1024
REQUEST_INTERVAL_S = 1.0
MAX_REDIRECTS = 3
ROBOTS_READ_LIMIT = 100_000
STREAM_CHUNK = 64 * 1024
USER_AGENT = "Teikningayfirferd-intake/2.0 (private local testing)"

A4_LONG_PT = 842.0
A4_SHORT_PT = 595.0
A4_TOLERANCE_PT = 2.0
WRONG_CONTENT_MIN_PAGES = 3
WRONG_CONTENT_MIN_LARGE_FRACTION = 0.5

#: Pre-registered seal (drawn by the reviewer before any run).
SEALED_FAMILIES = frozenset({"i2-f02", "i2-f03", "i2-f08", "i2-f09", "i2-f11"})
#: Floor-rule order beyond the first five (never unsealed).
SEAL_FLOOR_ORDER = (
    "i2-f14",
    "i2-f01",
    "i2-f12",
    "i2-f06",
    "i2-f15",
    "i2-f07",
    "i2-f04",
    "i2-f10",
    "i2-f05",
    "i2-f13",
)
FLOOR_MIN_LARGE_PAGES = 150
FLOOR_MIN_DISTINCT_PROJECTS = 4

#: Public per-family fields allowed for a sealed family (phase step 2).
SEALED_ALLOWED_FAMILY_FIELDS = frozenset(
    {
        "files",
        "bytes",
        "pages",
        "native_pages",
        "raster_pages",
        "large_pages",
        "page_size_classes",
        "status",
    }
)

# ---------------------------------------------------------------------------
# Candidate table (mirrors the final list in INTAKE2_SOURCES.md)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FamilySpec:
    code: str
    source_row: str
    hint: str
    urls: tuple[str, ...]


_A = "https://reykjavik.is/sites/default/files"
_K = "https://korpuskoli.reykjavik.is/sites/default/files"
_G = "https://www.gardabaer.is/media"

LISTED_FAMILIES: tuple[FamilySpec, ...] = (
    FamilySpec(
        "i2-f01",
        "A1",
        "gotur_veitur, götulýsing",
        (f"{_A}/2026-04/16293_-_bok_3_teikningasett_0.pdf",),
    ),
    FamilySpec(
        "i2-f02",
        "A3",
        "multi",
        (f"{_K}/2026-08/16314_utbodsbok_3_-_teikningasett.pdf",),
    ),
    FamilySpec(
        "i2-f03",
        "A4",
        "multi",
        (f"{_K}/2025-07/teikningasett_-20250515.pdf",),
    ),
    FamilySpec(
        "i2-f04",
        "A5",
        "multi",
        (f"{_A}/2025-08/utbodsbok_3_-_teikningar.pdf",),
    ),
    FamilySpec(
        "i2-f05",
        "A6",
        "arkitekt, lod",
        (f"{_A}/2023-05/Vi%C3%B0bur%C3%B0aflo%CC%88t%20teikningasett.pdf",),
    ),
    FamilySpec(
        "i2-f06",
        "A8",
        "lod, gotur_veitur",
        (f"{_A}/2024-05/grenndarstod-austurberg-einarsnes-langirimi_-_utbodsteikningar-v1.pdf",),
    ),
    FamilySpec(
        "i2-f07",
        "C1",
        "lagnir",
        (
            "https://www.ust.is/library/Skrar/Atvinnulif/Starfsleyfi/"
            "i-auglysingu/2012/Sagaplast/Sagaplast - Lagnateikning A.pdf",
        ),
    ),
    FamilySpec(
        "i2-f08",
        "reviewer",
        "rafmagn",
        (
            f"{_G}/2019-kirkjubol-staekkun-og-endurbaetur/"
            "2019-04-02-Raflagnateikningar-Kirkjulundur-1-UTBOD.pdf",
        ),
    ),
    FamilySpec(
        "i2-f09",
        "B1",
        "rafmagn",
        (f"{_G}/2021-alftanes-breidumyri-skolpdaelustod/07101-011.E04.001-1-ID-162118-.pdf",),
    ),
    FamilySpec(
        "i2-f10",
        "reviewer",
        "lagnir, loftraesting, rafmagn",
        (
            f"{_G}/file/urridaholtsskoli-utb-05-lagna-og-loftraesiteikningar-071118.pdf",
            f"{_G}/file/urridaholtsskoli-utb-05-raflagnateikningar-071118.pdf",
        ),
    ),
    FamilySpec(
        "i2-f11",
        "reviewer",
        "lagnir, loftraesting",
        ("https://gardabaer.is/media/2022-leikskolinn-urridaholti/03-LAG.pdf",),
    ),
    FamilySpec(
        "i2-f12",
        "reviewer",
        "burdarthol",
        (f"{_G}/file/17097utbodsteikningar.pdf",),
    ),
    FamilySpec(
        "i2-f13",
        "reviewer",
        "us_mep, rafmagn, loftraesting, lagnir",
        (
            "https://oa.mo.gov/sites/default/files/bid-opportunities/"
            "_T2421-01%20-%20Final%20Plans.pdf",
        ),
    ),
    FamilySpec(
        "i2-f14",
        "reviewer",
        "us_mep, loftraesting",
        (
            "https://oa.mo.gov/sites/default/files/bid-opportunities/"
            "_H2409-01%20Final%20Bid%20Plans.pdf",
        ),
    ),
    FamilySpec(
        "i2-f15",
        "reviewer",
        "us_mep, rafmagn, lagnir",
        (
            "https://oa.mo.gov/sites/default/files/bid-opportunities/"
            "W2501-01_5001_7815001008_Bid%20Documents_01-07-2026.pdf",
        ),
    ),
)

#: Used in this order only if a listed family fails its check.
REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("A2", f"{_A}/2026-04/16294_teikningasett.pdf"),
    ("A9", f"{_A}/2023-10/_hrannarstigur-djupgamar_teikningar-2023-10-16-_0.pdf"),
    ("A7", f"{_A}/2024-06/grenndarstod-thjodhildarstigur_-_utbodsteikningar.pdf"),
)

QUOTA_TARGETS: dict[str, int] = {
    "rafmagn": 3,
    "lagnir_loftraesting": 3,
    "burdarthol": 2,
    "civil_landscape": 2,
    "us_mep": 2,
}

# ---------------------------------------------------------------------------
# Small pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def site_of(value: str) -> str:
    """The host site of a URL or host: lower case, ``www.`` stripped."""

    host = value
    if "://" in value:
        host = urllib.parse.urlsplit(value).netloc
    host = host.split("@")[-1].split(":")[0].strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def host_of(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc.split("@")[-1].split(":")[0].strip().lower()


def request_url(url: str) -> str:
    """Percent-encode a path/query without double-encoding existing escapes.

    One approved source prints a literal space in its path; urllib rejects that
    as ``InvalidURL`` unless it is encoded first. The manifest keeps the exact
    approved URL; only the transport copy is encoded.
    """

    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~-._")
    query = urllib.parse.quote(parts.query, safe="=&%:@!$'()*+,;/?~-._")
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, path, query, parts.fragment)
    )


def is_forbidden_host(value: str) -> bool:
    site = site_of(value)
    return any(
        site == forbidden or site.endswith("." + forbidden)
        for forbidden in FORBIDDEN_HOSTS
    )


def is_allowed_site(value: str, allowed: Iterable[str] = ALLOWED_SITES) -> bool:
    site = site_of(value)
    if is_forbidden_host(site):
        return False
    return site in {site_of(item) for item in allowed}


def is_allowed_host(value: str, allowed: Iterable[str] = ALLOWED_SITES) -> bool:
    """True when both the exact host and its site are authorised."""

    host = host_of(value) if "://" in value else value.strip().lower()
    if not host or is_forbidden_host(host):
        return False
    return host in {item.lower() for item in allowed} or site_of(host) in {
        site_of(item) for item in allowed
    }


def is_larger_than_a4(width_pt: float, height_pt: float) -> bool:
    long_side = max(float(width_pt), float(height_pt))
    short_side = min(float(width_pt), float(height_pt))
    return (
        long_side > A4_LONG_PT + A4_TOLERANCE_PT
        or short_side > A4_SHORT_PT + A4_TOLERANCE_PT
    )


def wrong_content_class(pages: int, large_pages: int) -> str | None:
    """The count-only "wrong content" refusal (phase step 1).

    The phase defines wrong content by counts as *fewer than 50 % of its pages
    larger than A4 and fewer than 3 pages in total*. That is a conjunction: a
    file is refused only when it is both tiny and mostly A4-sized. A one-page
    large-format drawing therefore passes, and a longer mostly-A4 set also
    passes. No page is opened to judge its content.
    """

    if pages <= 0:
        return "unreadable_pdf"
    if pages < WRONG_CONTENT_MIN_PAGES and large_pages * 2 < pages:
        return "tiny_not_drawing"
    return None


def check_limits(
    files: int,
    total_bytes: int,
    next_bytes: int,
    families: int,
    max_families: int = MAX_FAMILIES,
    max_files: int = MAX_FILES,
    max_total_bytes: int = MAX_TOTAL_BYTES,
    max_file_bytes: int = MAX_FILE_BYTES,
) -> str | None:
    if families > max_families:
        return "family_limit"
    if files >= max_files:
        return "file_limit"
    if next_bytes > max_file_bytes:
        return "file_too_large"
    if total_bytes + next_bytes > max_total_bytes:
        return "byte_limit"
    return None


def replacement_order(failed_codes: Sequence[str]) -> list[tuple[str, str, str | None]]:
    """Assign the approved replacements, in order, to failed family codes.

    Returns ``(family_code, replacement_row, url)`` records; ``url`` is ``None``
    when the replacement list is exhausted. A replacement inherits the family
    code (and therefore its sealed/open status).
    """

    out: list[tuple[str, str, str | None]] = []
    index = 0
    for code in failed_codes:
        if index < len(REPLACEMENTS):
            row, url = REPLACEMENTS[index]
            index += 1
            out.append((code, row, url))
        else:
            out.append((code, "none", None))
    return out


def _forbidden_public_patterns() -> tuple[re.Pattern[str], ...]:
    return (
        re.compile(r"https?://", re.IGNORECASE),
        re.compile(r"\.pdf\b", re.IGNORECASE),
        re.compile(r"[A-Za-z]:\\"),
        re.compile(r"\.is/", re.IGNORECASE),
    )


def privacy_scan(value: Any) -> dict[str, int]:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    counts: Counter = Counter()
    for pattern in _forbidden_public_patterns():
        matches = pattern.findall(text)
        if matches:
            counts[pattern.pattern] = len(matches)
    return dict(counts)


def sealed_public_violations(payload: Any, sealed_codes: Iterable[str]) -> list[str]:
    """Per-family sealed information beyond the phase's allowed fields.

    A sealed family code may appear as a key only where the value is a mapping
    whose keys are all in :data:`SEALED_ALLOWED_FAMILY_FIELDS`. It may also
    appear as a value (the seal list itself, or an overlap pair label). It must
    never appear under ``open_families``.
    """

    sealed = {str(code) for code in sealed_codes}
    violations: list[str] = []

    def walk(value: Any, path: str) -> None:
        if isinstance(value, Mapping):
            for key, child in value.items():
                key_text = str(key)
                child_path = f"{path}/{key_text}" if path else key_text
                if key_text in sealed:
                    if path.endswith("open_families"):
                        violations.append(f"{child_path}: sealed code in open_families")
                    elif isinstance(child, Mapping):
                        extra = set(map(str, child)) - SEALED_ALLOWED_FAMILY_FIELDS
                        if extra:
                            violations.append(
                                f"{child_path}: fields {sorted(extra)} not allowed for a sealed family"
                            )
                    else:
                        violations.append(f"{child_path}: per-family value is not a mapping")
                walk(child, child_path)
        elif isinstance(value, (list, tuple)):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]")

    walk(payload, "")
    return violations


def normalize_identifier(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split()).strip().upper()


# ---------------------------------------------------------------------------
# HTTP (streamed; off-host redirects refused)
# ---------------------------------------------------------------------------


class _OffHostRedirect(Exception):
    def __init__(self, target: str) -> None:
        super().__init__(target)
        self.target = target


class _SameSiteRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_sites: Iterable[str]) -> None:
        super().__init__()
        self.allowed_sites = {site_of(item) for item in allowed_sites}

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        old_site = site_of(req.full_url)
        new_site = site_of(newurl)
        if new_site != old_site or new_site not in self.allowed_sites:
            raise _OffHostRedirect(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Throttle:
    def __init__(self, interval: float = REQUEST_INTERVAL_S) -> None:
        self.interval = interval
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        key = site_of(host)
        elapsed = time.monotonic() - self._last.get(key, 0.0)
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self._last[key] = time.monotonic()


def _opener(allowed_sites: Iterable[str]):
    return urllib.request.build_opener(_SameSiteRedirect(allowed_sites))


class _Robots:
    """robots.txt honoured with the same generic user agent and throttling."""

    def __init__(self, opener, throttle: _Throttle) -> None:
        self._opener = opener
        self._throttle = throttle
        self._cache: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _parser(self, url: str) -> urllib.robotparser.RobotFileParser | None:
        parsed = urllib.parse.urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in self._cache:
            return self._cache[origin]
        parser: urllib.robotparser.RobotFileParser | None = None
        try:
            self._throttle.wait(parsed.netloc)
            request = urllib.request.Request(
                f"{origin}/robots.txt", headers={"User-Agent": USER_AGENT}
            )
            with self._opener.open(request, timeout=30) as response:
                body = response.read(ROBOTS_READ_LIMIT + 1)
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(body.decode("utf-8", errors="replace").splitlines())
        except Exception:  # noqa: BLE001 - unreachable robots is not a block
            parser = None
        self._cache[origin] = parser
        return parser

    def allowed(self, url: str) -> bool:
        parser = self._parser(url)
        if parser is None:
            return True
        try:
            return parser.can_fetch(USER_AGENT, url)
        except Exception:  # noqa: BLE001
            return True


def _head(
    url: str,
    robots: _Robots,
    throttle: _Throttle,
    opener,
    allowed_sites: Iterable[str],
    timeout: int = 60,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": False,
        "status": None,
        "content_type": "",
        "declared_bytes": 0,
        "final_url": url,
        "error_class": None,
    }
    if not is_allowed_host(url, allowed_sites):
        out["error_class"] = "host_not_allowed"
        return out
    if not robots.allowed(request_url(url)):
        out["error_class"] = "robots_disallow"
        return out
    throttle.wait(host_of(url))
    request = urllib.request.Request(
        request_url(url),
        method="HEAD",
        headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"},
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            status = int(getattr(response, "status", 200))
            content_type = str(response.headers.get("Content-Type") or "")
            length = int(response.headers.get("Content-Length") or 0)
            final_url = response.geturl()
    except _OffHostRedirect:
        out["error_class"] = "offsite_redirect"
        return out
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        content_type = str(exc.headers.get("Content-Type") or "") if exc.headers else ""
        length = int(exc.headers.get("Content-Length") or 0) if exc.headers else 0
        final_url = url
        if status in (405, 501):
            out.update(
                ok=True,
                status=status,
                content_type=content_type,
                declared_bytes=0,
                final_url=url,
            )
            return out
    except Exception as exc:  # noqa: BLE001 - network/proxy refusal
        out["error_class"] = f"unreachable:{type(exc).__name__}"
        return out
    out["status"] = status
    out["content_type"] = content_type
    out["declared_bytes"] = length
    out["final_url"] = final_url
    if not is_allowed_host(final_url, allowed_sites):
        out["error_class"] = "offsite_redirect"
        return out
    if status in (401, 403):
        out["error_class"] = "gated_or_login"
        return out
    if status in (404, 410):
        out["error_class"] = f"http_{status}"
        return out
    if not 200 <= status < 300:
        out["error_class"] = f"http_{status}"
        return out
    if length and length > MAX_FILE_BYTES:
        out["error_class"] = "file_too_large"
        return out
    lowered = content_type.lower()
    if "html" in lowered or lowered.startswith("text/"):
        out["error_class"] = "not_pdf"
        return out
    out["ok"] = True
    return out


def _stream_get(
    url: str,
    target: Path,
    cap_bytes: int,
    throttle: _Throttle,
    opener,
    allowed_sites: Iterable[str],
    timeout: int = 120,
) -> dict[str, Any]:
    """A streamed GET that aborts at ``cap_bytes`` and never follows an off-host hop."""

    out: dict[str, Any] = {
        "ok": False,
        "status": None,
        "content_type": "",
        "bytes": 0,
        "sha256": "",
        "final_url": url,
        "error_class": None,
    }
    if not is_allowed_host(url, allowed_sites):
        out["error_class"] = "host_not_allowed"
        return out
    throttle.wait(host_of(url))
    request = urllib.request.Request(
        request_url(url),
        method="GET",
        headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"},
    )
    part = target.with_suffix(target.suffix + ".part")
    try:
        with opener.open(request, timeout=timeout) as response:
            status = int(getattr(response, "status", 200))
            content_type = str(response.headers.get("Content-Type") or "")
            declared = int(response.headers.get("Content-Length") or 0)
            final_url = response.geturl()
            out.update(status=status, content_type=content_type, final_url=final_url)
            if not is_allowed_host(final_url, allowed_sites):
                out["error_class"] = "offsite_redirect"
                return out
            if status in (401, 403):
                out["error_class"] = "gated_or_login"
                return out
            if status not in (200, 206):
                out["error_class"] = f"http_{status}"
                return out
            if declared and declared > cap_bytes:
                out["error_class"] = (
                    "file_too_large" if cap_bytes >= MAX_FILE_BYTES else "byte_limit"
                )
                return out
            digest = hashlib.sha256()
            total = 0
            target.parent.mkdir(parents=True, exist_ok=True)
            with part.open("wb") as handle:
                while True:
                    chunk = response.read(STREAM_CHUNK)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > cap_bytes:
                        handle.close()
                        part.unlink(missing_ok=True)
                        out["error_class"] = (
                            "file_too_large" if cap_bytes >= MAX_FILE_BYTES else "byte_limit"
                        )
                        out["bytes"] = total
                        return out
                    digest.update(chunk)
                    handle.write(chunk)
    except _OffHostRedirect:
        part.unlink(missing_ok=True)
        out["error_class"] = "offsite_redirect"
        return out
    except urllib.error.HTTPError as exc:
        part.unlink(missing_ok=True)
        out["error_class"] = f"http_{int(exc.code)}"
        return out
    except Exception as exc:  # noqa: BLE001 - network/proxy refusal
        part.unlink(missing_ok=True)
        out["error_class"] = f"unreachable:{type(exc).__name__}"
        return out
    with part.open("rb") as handle:
        signature = handle.read(5)
    if not signature.startswith(b"%PDF"):
        part.unlink(missing_ok=True)
        out["error_class"] = "not_pdf"
        return out
    part.replace(target)
    out["ok"] = True
    out["bytes"] = total
    out["sha256"] = digest.hexdigest()
    return out


def _pdf_page_stats(path: Path) -> dict[str, int]:
    """Page and larger-than-A4 counts only; no text is read or stored."""

    try:
        import fitz  # PyMuPDF
    except Exception:  # noqa: BLE001 - dependency absent is an unreadable class
        return {"pages": 0, "large_pages": 0}
    try:
        document = fitz.open(str(path))
    except Exception:  # noqa: BLE001 - broken PDF is a class
        return {"pages": 0, "large_pages": 0}
    try:
        pages = int(document.page_count)
        large = sum(
            1
            for page in document
            if is_larger_than_a4(page.rect.width, page.rect.height)
        )
        return {"pages": pages, "large_pages": large}
    finally:
        document.close()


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


def _accepted(record: Mapping[str, Any]) -> bool:
    return (
        str(record.get("status")) == "downloaded"
        and bool(record.get("sha256"))
        and Path(str(record.get("path") or "")).exists()
    )


def _accepted_bytes(records: Sequence[Mapping[str, Any]]) -> int:
    return sum(int(item.get("bytes") or 0) for item in records if _accepted(item))


def _record(
    family: str,
    cid: str,
    source_row: str,
    url: str,
    final_url: str,
    path: str,
    size: int,
    digest: str,
    status: str,
    error_class: str | None,
    pages: int = 0,
    large_pages: int = 0,
) -> dict[str, Any]:
    return {
        "family": family,
        "cid": cid,
        "source_row": source_row,
        "url": url,
        "final_url": final_url,
        "path": path,
        "bytes": int(size),
        "sha256": digest,
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "error_class": error_class,
        "pages": int(pages),
        "large_pages": int(large_pages),
    }


def acquire(
    manifest_path: Path = PRIVATE_MANIFEST,
    intake_root: Path = INTAKE_ROOT,
    allowed_sites: Iterable[str] = ALLOWED_SITES,
) -> dict[str, Any]:
    """Download the approved list within the hard limits (resumable)."""

    allowed = tuple(sorted({site_of(item) for item in allowed_sites}))
    throttle = _Throttle()
    opener = _opener(allowed)
    robots = _Robots(opener, throttle)

    existing = _load_json(manifest_path, {"files": []})
    records: list[dict[str, Any]] = list(
        {str(item["cid"]): item for item in (existing.get("files") or [])}.values()
    )
    by_cid = {str(item["cid"]): item for item in records}
    accepted = [item for item in records if _accepted(item)]
    observed_families = {str(item["family"]) for item in accepted}
    total_bytes = _accepted_bytes(records)
    failures = 0
    refused = 0
    downloaded = 0
    skipped = 0
    replacements_used: list[dict[str, str]] = []
    replacement_cursor = int(existing.get("replacement_cursor") or 0)

    def fetch(
        family: str, cid: str, source_row: str, url: str, ordinal: int
    ) -> dict[str, Any]:
        nonlocal total_bytes, downloaded, refused, failures

        previous = by_cid.get(cid)
        if previous is not None:
            if _accepted(previous):
                if (
                    Path(str(previous["path"])).exists()
                    and ev8a.sha256_file(Path(str(previous["path"]))) == previous["sha256"]
                ):
                    return previous
            else:
                previous_status = str(previous.get("status") or "")
                if previous_status and not previous_status.startswith("unreachable"):
                    return previous
        gate = check_limits(
            files=len([item for item in records if _accepted(item)]),
            total_bytes=total_bytes,
            next_bytes=0,
            families=len(observed_families | {family}),
        )
        if gate in ("family_limit", "file_limit"):
            record = _record(
                family, cid, source_row, url, url, "", 0, "", "refused", gate
            )
            by_cid[cid] = record
            records.append(record)
            refused += 1
            return record
        head = _head(url, robots, throttle, opener, allowed)
        if not head["ok"]:
            record = _record(
                family,
                cid,
                source_row,
                url,
                str(head.get("final_url") or url),
                "",
                0,
                "",
                str(head.get("error_class") or "head_failed"),
                str(head.get("error_class") or "head_failed"),
            )
            by_cid[cid] = record
            records.append(record)
            failures += 1
            return record
        remaining = max(0, MAX_TOTAL_BYTES - total_bytes)
        cap = min(MAX_FILE_BYTES, remaining)
        target = intake_root / family / f"pdf-{ordinal:02d}.pdf"
        result = _stream_get(
            url, target, cap, throttle, opener, allowed
        )
        if not result["ok"]:
            record = _record(
                family,
                cid,
                source_row,
                url,
                str(result.get("final_url") or url),
                "",
                int(result.get("bytes") or 0),
                str(result.get("sha256") or ""),
                str(result.get("error_class") or "download_failed"),
                str(result.get("error_class") or "download_failed"),
            )
            by_cid[cid] = record
            records.append(record)
            failures += 1
            return record
        stats = _pdf_page_stats(target)
        refusal = wrong_content_class(stats["pages"], stats["large_pages"])
        if refusal is not None:
            target.unlink(missing_ok=True)
            record = _record(
                family,
                cid,
                source_row,
                url,
                str(result.get("final_url") or url),
                "",
                int(result.get("bytes") or 0),
                str(result.get("sha256") or ""),
                "wrong_content",
                refusal,
                stats["pages"],
                stats["large_pages"],
            )
            by_cid[cid] = record
            records.append(record)
            refused += 1
            return record
        gate = check_limits(
            files=len([item for item in records if _accepted(item)]),
            total_bytes=total_bytes,
            next_bytes=int(result["bytes"]),
            families=len(observed_families | {family}),
        )
        if gate:
            target.unlink(missing_ok=True)
            record = _record(
                family,
                cid,
                source_row,
                url,
                str(result.get("final_url") or url),
                "",
                int(result.get("bytes") or 0),
                str(result.get("sha256") or ""),
                "refused",
                gate,
                stats["pages"],
                stats["large_pages"],
            )
            by_cid[cid] = record
            records.append(record)
            refused += 1
            return record
        record = _record(
            family,
            cid,
            source_row,
            url,
            str(result.get("final_url") or url),
            str(target),
            int(result["bytes"]),
            str(result["sha256"]),
            "downloaded",
            None,
            stats["pages"],
            stats["large_pages"],
        )
        record["original_name"] = urllib.parse.unquote(
            urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]
        )
        by_cid[cid] = record
        records.append(record)
        accepted.append(record)
        observed_families.add(family)
        total_bytes += int(result["bytes"])
        downloaded += 1
        return record

    for spec in LISTED_FAMILIES:
        family_accepted_before = [
            item for item in records if item.get("family") == spec.code and _accepted(item)
        ]
        if family_accepted_before:
            skipped += 1
            continue
        family_ok = False
        for index, url in enumerate(spec.urls, start=1):
            cid = f"{spec.code}-{index}"
            record = fetch(spec.code, cid, spec.source_row, url, index)
            if _accepted(record):
                family_ok = True
        if family_ok:
            continue
        while not family_ok and replacement_cursor < len(REPLACEMENTS):
            row, url = REPLACEMENTS[replacement_cursor]
            replacement_cursor += 1
            cid = f"{spec.code}-{row}"
            record = fetch(spec.code, cid, row, url, 1)
            if _accepted(record):
                family_ok = True
        if not family_ok:
            failures += 1

    replacement_rows = {row for row, _url in REPLACEMENTS}
    replacements_used = [
        {"family": str(item["family"]), "replacement": str(item["source_row"])}
        for item in records
        if _accepted(item) and str(item.get("source_row")) in replacement_rows
    ]
    replacements_used.sort(key=lambda item: (item["family"], item["replacement"]))

    payload = {
        "phase": PHASE,
        "note": (
            "PRIVATE manifest: URLs, original file names and per-file detail. "
            "Never published. Published artefacts carry counts and class names only."
        ),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "replacement_cursor": replacement_cursor,
        "files": sorted({str(item["cid"]): item for item in records}.values(), key=lambda item: str(item["cid"])),
        "replacements_used": replacements_used,
    }
    _write_json(manifest_path, payload)
    unique = payload["files"]
    accepted_final = [item for item in unique if _accepted(item)]
    return {
        "downloaded": downloaded,
        "skipped_existing": skipped,
        "errors": failures,
        "refused_or_gated": refused,
        "files": len(accepted_final),
        "families": len({str(item["family"]) for item in accepted_final}),
        "bytes": sum(int(item.get("bytes") or 0) for item in accepted_final),
        "replacements_used": replacements_used,
    }


# ---------------------------------------------------------------------------
# Characterisation, pipeline and measurement
# ---------------------------------------------------------------------------


class _Ev8aContext:
    """Point the imported EV-8A helpers at this phase's private roots."""

    def __enter__(self) -> None:
        self._old = (
            ev8a.PHASE,
            ev8a.INTAKE_ROOT,
            ev8a.TEMP_ROOT,
            ev8a.PRIVATE_MANIFEST,
            ev8a.RUN_STATE,
            ev8a.CHARACTERISTICS,
            ev8a.OVERLAY_INDEX,
        )
        ev8a.PHASE = PHASE
        ev8a.INTAKE_ROOT = INTAKE_ROOT
        ev8a.TEMP_ROOT = TEMP_ROOT
        ev8a.PRIVATE_MANIFEST = PRIVATE_MANIFEST
        ev8a.RUN_STATE = RUN_STATE
        ev8a.CHARACTERISTICS = CHARACTERISTICS
        ev8a.OVERLAY_INDEX = OVERLAY_INDEX

    def __exit__(self, *_exc) -> None:
        (
            ev8a.PHASE,
            ev8a.INTAKE_ROOT,
            ev8a.TEMP_ROOT,
            ev8a.PRIVATE_MANIFEST,
            ev8a.RUN_STATE,
            ev8a.CHARACTERISTICS,
            ev8a.OVERLAY_INDEX,
        ) = self._old


def characterise(
    manifest_path: Path = PRIVATE_MANIFEST,
    characteristics_path: Path = CHARACTERISTICS,
) -> dict[str, Any]:
    with _Ev8aContext():
        ev8a.CHARACTERISTICS = characteristics_path
        payload = ev8a.characterise(manifest_path)
    _write_json(characteristics_path, payload)
    return payload


def run_pipeline(
    manifest_path: Path = PRIVATE_MANIFEST,
    run_state_path: Path = RUN_STATE,
    timeout_s: int = 1800,
) -> dict[str, Any]:
    with _Ev8aContext():
        return ev8a.run_pipeline(manifest_path, run_state_path, timeout_s)


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(data_root) / DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def _page_labels(data_root: Path) -> dict[str, dict[str, Any]]:
    """Per-page EV-8A class, A4-format flag and native/raster class.

    Only class names, booleans and the page key are returned; page text is
    never stored.
    """

    import fitz  # PyMuPDF

    labels: dict[str, dict[str, Any]] = {}
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return labels
        run = conn.execute(
            "SELECT source_root FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        source_root = Path(str(run["source_root"])) if run and run["source_root"] else None
        if source_root is None:
            return labels
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT rp.page_uid, rp.page_index, rf.rel_path "
                "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                "WHERE rp.run_id = ?",
                (run_id,),
            )
        ]
    finally:
        conn.close()
    documents: dict[str, Any] = {}
    try:
        for row in rows:
            rel_path = str(row["rel_path"])
            try:
                document = documents.get(rel_path)
                if document is None:
                    document = fitz.open(str(source_root / rel_path))
                    documents[rel_path] = document
                page = document[int(row["page_index"])]
                text = page.get_text("text") or ""
                head = " ".join(text.split())[:120]
                label = ev8a.classify_sheet_title(head)
                rect = page.rect
                labels[str(row["page_uid"])] = {
                    "label": label,
                    "large": is_larger_than_a4(rect.width, rect.height),
                    "native": ev8a.classify_raster_page(text) == "native_text",
                }
            except Exception:  # noqa: BLE001 - a missing/failed page is a class
                labels[str(row["page_uid"])] = {
                    "label": "unreadable",
                    "large": False,
                    "native": False,
                }
    finally:
        for document in documents.values():
            try:
                document.close()
            except Exception:  # noqa: BLE001
                pass
    return labels


def identity_rates_drawing(
    data_root: Path, drawing_pages: set[str]
) -> dict[str, Any]:
    """Identity extraction over the pages EV-8A calls drawing pages."""

    out: dict[str, Any] = {
        "drawing_pages": len(drawing_pages),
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
        for page in drawing_pages:
            row = identities.get(page)
            if row is not None:
                if str(row["normalized_identifier"] or "").strip():
                    out["with_drawing_number"] += 1
                if str(row["titleblock_identifier"] or "").strip():
                    out["with_titleblock_number"] += 1
                sources[str(row["identifier_source"] or "none")] += 1
                if str(row["drawing_title"] or "").strip():
                    out["with_title"] += 1
                if str(row["revision_issue"] or "").strip():
                    out["with_revision"] += 1
                if str(row["normalized_identifier"] or "").strip() or str(
                    row["drawing_title"] or ""
                ).strip():
                    out["with_any_identity"] += 1
            if page in project_pages:
                out["with_project_number"] += 1
        out["identifier_sources"] = dict(sorted(sources.items()))
    finally:
        conn.close()
    return out


def findings_on_pages(data_root: Path, page_uids: set[str]) -> dict[str, Any]:
    """Current findings with evidence on ``page_uids`` (rule ids only)."""

    out: dict[str, Any] = {"findings": 0, "by_rule": {}}
    if not page_uids:
        return out
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return out
        detection_id = ev8a._latest_detection(conn, run_id)
        sql = "SELECT finding_id, rule_id FROM findings WHERE run_id = ?"
        args: list[Any] = [run_id]
        if detection_id is not None:
            sql += " AND last_seen_detection_id = ?"
            args.append(detection_id)
        findings = {int(row["finding_id"]): str(row["rule_id"]) for row in conn.execute(sql, args)}
        if not findings:
            return out
        hit: set[int] = set()
        for row in conn.execute(
            "SELECT DISTINCT finding_id, page_uid FROM finding_evidence"
        ):
            finding_id = int(row["finding_id"])
            if finding_id in findings and str(row["page_uid"] or "") in page_uids:
                hit.add(finding_id)
        by_rule: Counter = Counter(findings[finding_id] for finding_id in hit)
        out["findings"] = len(hit)
        out["by_rule"] = dict(sorted(by_rule.items()))
    finally:
        conn.close()
    return out


def overlap_values(data_root: Path) -> dict[str, set[str]]:
    """Extracted sheet and project numbers, normalised; never published raw."""

    sheets: set[str] = set()
    projects: set[str] = set()
    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return {"sheet_numbers": sheets, "project_numbers": projects}
        for row in conn.execute(
            "SELECT normalized_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ):
            value = normalize_identifier(row[0])
            if value:
                sheets.add(value)
        for row in conn.execute(
            "SELECT field_value FROM titleblock_fields WHERE run_id = ? "
            "AND field_key IN ('project_number', 'project_no')",
            (run_id,),
        ):
            value = normalize_identifier(row[0])
            if value:
                projects.add(value)
    finally:
        conn.close()
    return {"sheet_numbers": sheets, "project_numbers": projects}


def family_metrics(entry: Mapping[str, Any]) -> dict[str, Any]:
    data_root = Path(str(entry["data_root"]))
    labels = _page_labels(data_root)
    drawing = {uid for uid, item in labels.items() if item["label"] != ev8a.NOT_A_DRAWING}
    text_only = {uid for uid, item in labels.items() if item["label"] == ev8a.NOT_A_DRAWING}
    sizes: Counter = Counter()
    for item in labels.values():
        rect_large = bool(item["large"])
        sizes["large"] += 1 if rect_large else 0
    findings = ev8a.findings_census(data_root)
    coverage = ev8a.coverage_census(data_root)
    funnel = ev8a.funnel_counts(data_root)
    return {
        "available": True,
        "status": entry.get("status"),
        "stages": entry.get("stages") or {},
        "pages": len(labels),
        "drawing_pages": len(drawing),
        "text_only_pages": len(text_only),
        "large_pages": int(sizes.get("large", 0)),
        "native_pages": sum(1 for item in labels.values() if item["native"]),
        "raster_pages": sum(1 for item in labels.values() if not item["native"]),
        "page_size_classes": {},
        "identity_drawing_pages": identity_rates_drawing(data_root, drawing),
        "identity_all_pages": ev8a.identity_rates(data_root),
        "findings": findings,
        "coverage": coverage,
        "funnel": funnel,
        "text_only_findings": findings_on_pages(data_root, text_only),
    }


# ---------------------------------------------------------------------------
# Overlap, floor rule, quota and baseline
# ---------------------------------------------------------------------------


def _union_find_components(codes: Sequence[str], edges: Sequence[tuple[str, str]]) -> int:
    parent = {code: code for code in codes}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for left, right in edges:
        if left in parent and right in parent:
            root_left, root_right = find(left), find(right)
            if root_left != root_right:
                parent[root_right] = root_left
    return len({find(code) for code in codes})


def floor_decision(
    large_pages: Mapping[str, int],
    overlaps: Mapping[str, Mapping[str, set[str]]],
    sealed_codes: Iterable[str] = SEALED_FAMILIES,
) -> dict[str, Any]:
    """Apply the pre-registered sealed floor rule; never unseal."""

    sealed = [code for code in LISTED_FAMILIES if code.code in set(sealed_codes)]
    codes = [spec.code for spec in sealed]

    def edges_for(active: Sequence[str]) -> list[tuple[str, str]]:
        edges: list[tuple[str, str]] = []
        for index, left in enumerate(active):
            for right in active[index + 1 :]:
                shared_sheets = overlaps[left]["sheet_numbers"] & overlaps[right]["sheet_numbers"]
                shared_projects = overlaps[left]["project_numbers"] & overlaps[right]["project_numbers"]
                if shared_sheets or shared_projects:
                    edges.append((left, right))
        return edges

    active = list(codes)
    added: list[str] = []
    while True:
        pages = sum(int(large_pages.get(code, 0)) for code in active)
        projects = _union_find_components(active, edges_for(active))
        met = pages >= FLOOR_MIN_LARGE_PAGES and projects >= FLOOR_MIN_DISTINCT_PROJECTS
        if met:
            break
        candidate = next(
            (code for code in SEAL_FLOOR_ORDER if code not in active), None
        )
        if candidate is None:
            break
        active.append(candidate)
        added.append(candidate)
    pages = sum(int(large_pages.get(code, 0)) for code in active)
    projects = _union_find_components(active, edges_for(active))
    return {
        "sealed_codes": active,
        "added_codes": added,
        "large_pages": pages,
        "distinct_projects": projects,
        "pages_floor": FLOOR_MIN_LARGE_PAGES,
        "projects_floor": FLOOR_MIN_DISTINCT_PROJECTS,
        "met": pages >= FLOOR_MIN_LARGE_PAGES and projects >= FLOOR_MIN_DISTINCT_PROJECTS,
    }


def overlap_report(
    overlaps: Mapping[str, Mapping[str, set[str]]],
) -> dict[str, Any]:
    codes = [spec.code for spec in LISTED_FAMILIES]
    pairs: list[dict[str, Any]] = []
    for index, left in enumerate(codes):
        for right in codes[index + 1 :]:
            shared_sheets = overlaps[left]["sheet_numbers"] & overlaps[right]["sheet_numbers"]
            shared_projects = overlaps[left]["project_numbers"] & overlaps[right]["project_numbers"]
            pairs.append(
                {
                    "a": left,
                    "b": right,
                    "sheet_numbers": len(shared_sheets),
                    "project_numbers": len(shared_projects),
                }
            )
    return {
        "pairs": pairs,
        "non_zero_pairs": sum(
            1 for pair in pairs if pair["sheet_numbers"] or pair["project_numbers"]
        ),
    }


def _quota_bucket(hint: str) -> set[str]:
    lowered = hint.lower()
    buckets: set[str] = set()
    if "rafmagn" in lowered:
        buckets.add("rafmagn")
    if "lagnir" in lowered or "loftraesting" in lowered:
        buckets.add("lagnir_loftraesting")
    if "burdarthol" in lowered:
        buckets.add("burdarthol")
    if "us_mep" in lowered:
        buckets.add("us_mep")
    if "gotur_veitur" in lowered or "lod" in lowered:
        buckets.add("civil_landscape")
    return buckets


def quota_report(
    obtained_codes: Iterable[str],
) -> dict[str, Any]:
    obtained = set(obtained_codes)
    counts: Counter = Counter()
    for spec in LISTED_FAMILIES:
        if spec.code not in obtained:
            continue
        for bucket in _quota_bucket(spec.hint):
            counts[bucket] += 1
    return {
        "targets": dict(sorted(QUOTA_TARGETS.items())),
        "obtained": {key: int(counts.get(key, 0)) for key in sorted(QUOTA_TARGETS)},
        "satisfied": {
            key: int(counts.get(key, 0)) >= target
            for key, target in sorted(QUOTA_TARGETS.items())
        },
    }


def _sum_identity(items: Sequence[Mapping[str, Any]], key: str) -> dict[str, Any]:
    totals: dict[str, Any] = {}
    sources: Counter = Counter()
    for item in items:
        identity = item.get(key) or {}
        for name, value in identity.items():
            if isinstance(value, int):
                totals[name] = int(totals.get(name, 0)) + value
            elif name == "identifier_sources" and isinstance(value, Mapping):
                sources.update({str(k): int(v) for k, v in value.items()})
    totals["identifier_sources"] = dict(sorted(sources.items()))
    return totals


def _sum_findings(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    total = 0
    by_rule: Counter = Counter()
    by_severity: Counter = Counter()
    by_status: Counter = Counter()
    for item in items:
        findings = item.get("findings") or {}
        total += int(findings.get("findings") or 0)
        by_rule.update({str(k): int(v) for k, v in (findings.get("by_rule") or {}).items()})
        by_severity.update(
            {str(k): int(v) for k, v in (findings.get("by_severity") or {}).items()}
        )
        by_status.update(
            {str(k): int(v) for k, v in (findings.get("by_review_status") or {}).items()}
        )
    return {
        "findings": total,
        "by_rule": dict(sorted(by_rule.items())),
        "by_severity": dict(sorted(by_severity.items())),
        "by_review_status": dict(sorted(by_status.items())),
    }


def _sum_coverage(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    pairs = 0
    clean_zero = 0
    could_not = 0
    outcomes: Counter = Counter()
    for item in items:
        coverage = item.get("coverage") or {}
        pairs += int(coverage.get("pairs") or 0)
        clean_zero += int(coverage.get("clean_but_examined_zero") or 0)
        could_not += int(coverage.get("could_not_check") or 0)
        outcomes.update(
            {str(k): int(v) for k, v in (coverage.get("outcomes") or {}).items()}
        )
    return {
        "pairs": pairs,
        "clean_but_examined_zero": clean_zero,
        "could_not_check": could_not,
        "outcomes": dict(sorted(outcomes.items())),
    }


def _sum_funnel(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    annotations = 0
    chains = 0
    stages: Counter = Counter()
    sub_reasons: Counter = Counter()
    for item in items:
        funnel = item.get("funnel") or {}
        annotations += int(funnel.get("annotations") or 0)
        chains += int(funnel.get("chains") or 0)
        stages.update({str(k): int(v) for k, v in (funnel.get("stages") or {}).items()})
        sub_reasons.update(
            {str(k): int(v) for k, v in (funnel.get("sub_reasons") or {}).items()}
        )
    return {
        "annotations": annotations,
        "stages": dict(sorted(stages.items())),
        "sub_reasons": dict(sorted(sub_reasons.items())),
        "chains": chains,
    }


def _sum_text_findings(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    total = 0
    by_rule: Counter = Counter()
    for item in items:
        payload = item.get("text_only_findings") or {}
        total += int(payload.get("findings") or 0)
        by_rule.update({str(k): int(v) for k, v in (payload.get("by_rule") or {}).items()})
    return {"findings": total, "by_rule": dict(sorted(by_rule.items()))}


def _public_family(metrics: Mapping[str, Any], spec: FamilySpec) -> dict[str, Any]:
    return {
        "hint": spec.hint,
        "source_row": spec.source_row,
        "available": True,
        "status": metrics.get("status"),
        "pages": int(metrics.get("pages") or 0),
        "drawing_pages": int(metrics.get("drawing_pages") or 0),
        "text_only_pages": int(metrics.get("text_only_pages") or 0),
        "native_pages": int(metrics.get("native_pages") or 0),
        "raster_pages": int(metrics.get("raster_pages") or 0),
        "large_pages": int(metrics.get("large_pages") or 0),
        "identity_drawing_pages": metrics.get("identity_drawing_pages") or {},
        "identity_all_pages": metrics.get("identity_all_pages") or {},
        "findings": metrics.get("findings") or {},
        "coverage": metrics.get("coverage") or {},
        "funnel": metrics.get("funnel") or {},
        "text_only_findings": metrics.get("text_only_findings") or {},
        "stages": metrics.get("stages") or {},
    }


def _sealed_pool(metrics: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    sizes: Counter = Counter()
    for item in metrics:
        sizes.update({str(k): int(v) for k, v in (item.get("page_size_classes") or {}).items()})
    return {
        "families": len(metrics),
        "pages": sum(int(item.get("pages") or 0) for item in metrics),
        "drawing_pages": sum(int(item.get("drawing_pages") or 0) for item in metrics),
        "text_only_pages": sum(int(item.get("text_only_pages") or 0) for item in metrics),
        "native_pages": sum(int(item.get("native_pages") or 0) for item in metrics),
        "raster_pages": sum(int(item.get("raster_pages") or 0) for item in metrics),
        "large_pages": sum(int(item.get("large_pages") or 0) for item in metrics),
        "page_size_classes": dict(sorted(sizes.items())),
        "identity_drawing_pages": _sum_identity(metrics, "identity_drawing_pages"),
        "identity_all_pages": _sum_identity(metrics, "identity_all_pages"),
        "findings": _sum_findings(metrics),
        "coverage": _sum_coverage(metrics),
        "funnel": _sum_funnel(metrics),
        "text_only_findings": _sum_text_findings(metrics),
    }


def baseline_comparison(open_codes: Iterable[str]) -> dict[str, Any]:
    """Pooled metrics for the 8 open intake-1 families and the 10 known families."""

    payload = _load_json(BASELINE_8A, {})
    families = payload.get("families") or {}
    wanted = set(open_codes)
    intake1 = [
        item
        for code, item in sorted(families.items())
        if code in wanted and item.get("available")
    ]
    known = payload.get("baseline_known_families") or {}
    known_totals = dict(known.get("totals") or {})
    known_findings = int(known_totals.pop("findings", 0) or 0)
    zero_annotations = [
        code
        for code in (payload.get("families_with_zero_dimension_annotations") or [])
        if code in wanted
    ]
    return {
        "intake1_open_families": {
            "requested": len(wanted),
            "available": len(intake1),
            "identity_all_pages": _sum_identity(intake1, "identity"),
            "findings": _sum_findings(intake1),
            "coverage": _sum_coverage(intake1),
            "funnel": _sum_funnel(intake1),
            "families_with_zero_annotations": len(zero_annotations),
        },
        "known_families": {
            "available": bool(known.get("available")),
            "families": int(known.get("families") or 0),
            "identity_all_pages": {
                key: int(value) for key, value in known_totals.items()
            },
            "findings": known_findings,
        },
    }


# ---------------------------------------------------------------------------
# Reviewer overlays (OPEN families only)
# ---------------------------------------------------------------------------


def overlays(
    open_codes: Iterable[str],
    run_state_path: Path = RUN_STATE,
    index_path: Path = OVERLAY_INDEX,
) -> dict[str, Any]:
    import fitz  # noqa: F401 - imported by the reused helpers

    import ev7a_findings_samples as ev7a

    open_set = set(open_codes)
    state = _load_json(run_state_path, {"families": {}})
    output_dir = TEMP_ROOT / "overlays"
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    index: dict[str, Any] = {
        "phase": PHASE,
        "note": (
            "PRIVATE reviewer index: findings, reading classes and image names "
            "only. No drawing text, value, title or identifier is stored. "
            "OPEN families only."
        ),
        "families": {},
    }
    total_images = 0
    for family, entry in sorted((state.get("families") or {}).items()):
        if family not in open_set:
            continue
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
        readings = ev8a._reading_overlays(family, Path(entry["data_root"]), images_dir)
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


# ---------------------------------------------------------------------------
# Census (public counts only)
# ---------------------------------------------------------------------------


def _host_class(family: str, replacements_used: Iterable[Mapping[str, str]]) -> str:
    replacement = {str(item["family"]) for item in replacements_used}
    if family in replacement:
        return "reykjavik"
    spec = next((item for item in LISTED_FAMILIES if item.code == family), None)
    if spec is None or not spec.urls:
        return "other"
    site = site_of(spec.urls[0])
    return {
        "reykjavik.is": "reykjavik",
        "korpuskoli.reykjavik.is": "reykjavik_korpuskoli",
        "gardabaer.is": "gardabaer",
        "ust.is": "ust",
        "vegagerdin.is": "vegagerdin",
        "oa.mo.gov": "oa_mo",
    }.get(site, "other")


def build_census(
    out_path: Path = RESULTS_PATH,
    manifest_path: Path = PRIVATE_MANIFEST,
    characteristics_path: Path = CHARACTERISTICS,
    run_state_path: Path = RUN_STATE,
) -> dict[str, Any]:
    manifest = _load_json(manifest_path, {"files": []})
    characteristics = _load_json(characteristics_path, {"families": {}}).get("families", {})
    state = _load_json(run_state_path, {"families": {}})
    accepted = [item for item in (manifest.get("files") or []) if _accepted(item)]
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in accepted:
        by_family[str(item["family"])].append(item)

    metrics: dict[str, dict[str, Any]] = {}
    overlaps: dict[str, dict[str, set[str]]] = {}
    for spec in LISTED_FAMILIES:
        family = spec.code
        entry = (state.get("families") or {}).get(family)
        if not entry or entry.get("status") != "completed":
            overlaps[family] = {"sheet_numbers": set(), "project_numbers": set()}
            continue
        data_root = Path(str(entry["data_root"]))
        detail = family_metrics(entry)
        detail["page_size_classes"] = dict(
            (characteristics.get(family) or {}).get("page_size_classes") or {}
        )
        metrics[family] = detail
        overlaps[family] = overlap_values(data_root)

    acquisition_families: dict[str, Any] = {}
    for spec in LISTED_FAMILIES:
        family = spec.code
        records = by_family.get(family) or []
        detail = characteristics.get(family) or {}
        entry = (state.get("families") or {}).get(family) or {}
        if not records:
            pipeline_status = "not_obtained"
        elif entry.get("status"):
            pipeline_status = str(entry.get("status"))
        else:
            pipeline_status = "not_run"
        acquisition_families[family] = {
            "files": len(records),
            "bytes": sum(int(item.get("bytes") or 0) for item in records),
            "pages": int(detail.get("pages") or 0),
            "native_pages": int(detail.get("native_pages") or 0),
            "raster_pages": int(detail.get("raster_pages") or 0),
            "large_pages": sum(int(item.get("large_pages") or 0) for item in records),
            "page_size_classes": dict(detail.get("page_size_classes") or {}),
            "status": pipeline_status,
        }

    large_pages = {
        spec.code: int((acquisition_families.get(spec.code) or {}).get("large_pages") or 0)
        for spec in LISTED_FAMILIES
    }
    floor = floor_decision(large_pages, overlaps)
    sealed = set(floor["sealed_codes"])
    open_codes = [spec.code for spec in LISTED_FAMILIES if spec.code not in sealed]

    public_open: dict[str, Any] = {}
    for spec in LISTED_FAMILIES:
        if spec.code in sealed:
            continue
        detail = metrics.get(spec.code)
        if detail is None:
            public_open[spec.code] = {
                "hint": spec.hint,
                "source_row": spec.source_row,
                "available": False,
                "status": (state.get("families", {}).get(spec.code) or {}).get("status"),
            }
            continue
        public_open[spec.code] = _public_family(detail, spec)

    sealed_metrics = [metrics[code] for code in floor["sealed_codes"] if code in metrics]
    sealed_acquisition = {
        key: {
            field: acquisition_families[key][field]
            for field in SEALED_ALLOWED_FAMILY_FIELDS
            if field in acquisition_families[key]
        }
        for key in floor["sealed_codes"]
        if key in acquisition_families
    }

    obtained_codes = [spec.code for spec in LISTED_FAMILIES if by_family.get(spec.code)]
    payload: dict[str, Any] = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, family codes, discipline labels, rule ids and class names "
            "only. No drawing text, title, identifier, file name, URL, printed "
            "value or coordinate is stored."
        ),
        "method": {
            "acquisition": (
                "HEAD, then a streamed GET with a hard 150 MB and 2.5 GB cap; "
                "authorised hosts only; robots.txt honoured; 1 request/second/host; "
                "off-host redirects not followed"
            ),
            "replacements": "A2, A9, A7 in order; a replacement inherits the family code",
            "wrong_content": (
                "count-only conjunction: unreadable, or fewer than 3 pages AND "
                "fewer than half the pages larger than A4"
            ),
            "pipeline": (
                "bridge scan + pipeline extract/index/detect with "
                "--native-dimension-comparison; no OCR, no provider, no tuning"
            ),
            "page_classes": (
                "EV-8A characterisation: a drawing page is a page whose first-120-"
                "character title label is not `not_a_drawing`; a text-only page is "
                "one labelled `not_a_drawing`"
            ),
            "identity": (
                "over drawing pages: normalized_identifier / titleblock_identifier / "
                "drawing_title / revision_issue non-empty and titleblock project "
                "number; identity_all_pages repeats the EV-8A all-page definition"
            ),
            "funnel": "ev6a_checkability_funnel helpers imported, not copied",
            "overlap": (
                "normalised extracted sheet numbers and project numbers per family; "
                "only pairwise counts are published"
            ),
            "floor_rule": (
                "pre-registered in INTAKE2_SOURCES.md; sealed codes are never unsealed "
                "and shared sheet/project numbers merge two families into one project"
            ),
        },
        "seal": {
            "sealed_codes": floor["sealed_codes"],
            "open_codes": open_codes,
            "added_codes": floor["added_codes"],
            "floor": {
                key: floor[key]
                for key in (
                    "large_pages",
                    "distinct_projects",
                    "pages_floor",
                    "projects_floor",
                    "met",
                )
            },
        },
        "acquisition": {
            "families": len({spec.code for spec in LISTED_FAMILIES if by_family.get(spec.code)}),
            "files": len(accepted),
            "bytes": sum(int(item.get("bytes") or 0) for item in accepted),
            "limits": {
                "families": MAX_FAMILIES,
                "files": MAX_FILES,
                "bytes": MAX_TOTAL_BYTES,
                "bytes_per_file": MAX_FILE_BYTES,
            },
            "replacements_used": [
                {"family": str(item["family"]), "replacement": str(item["replacement"])}
                for item in (manifest.get("replacements_used") or [])
            ],
            "per_family": acquisition_families,
        },
        "open_families": public_open,
        "sealed": {
            "families": len(sealed_metrics),
            "acquisition": sealed_acquisition,
            "pooled": _sealed_pool(sealed_metrics) if sealed_metrics else {},
        },
        "overlap": overlap_report(overlaps),
        "quota": quota_report(obtained_codes),
        "baseline": baseline_comparison(
            ["i1-f01", "i1-f03", "i1-f07", "i1-f08", "i1-f10", "i1-f12", "i1-f13", "i1-f16"]
        ),
    }
    payload["privacy"] = privacy_scan(payload)
    violations = sealed_public_violations(payload, sealed)
    payload["sealed_guard"] = {"violations": violations, "clean": not violations}
    _write_json(out_path, payload)
    return payload


def write_manifest(
    payload: Mapping[str, Any],
    path: Path = MANIFEST_PATH,
) -> None:
    replacement_rows = list(payload["acquisition"]["replacements_used"])
    replacement_map = ", ".join(
        f"{item['family']}<-{item['replacement']}" for item in replacement_rows
    ) or "none"
    sealed = set(payload["seal"]["sealed_codes"])
    lines = [
        "# Intake-2 manifest — EV-10B blind corpus (counts only)",
        "",
        "Acquired under the owner's limited-download authorisation (private local "
        "testing only; raw PDFs are never committed). One project per family.",
        "Sealed families are counts only. Host is a class, not a URL. Discipline is "
        "the reviewer's hint and is unverified.",
        "",
        "| Family | Seal | Discipline hint | Source host class | Pages | Files | Bytes |",
        "|---|---|---|---|---|---|---|",
    ]
    for spec in LISTED_FAMILIES:
        family = spec.code
        item = (payload["acquisition"]["per_family"] or {}).get(family) or {}
        lines.append(
            "| {family} | {seal} | {hint} | {host} | {pages} | {files} | {bytes} |".format(
                family=family,
                seal="sealed" if family in sealed else "open",
                hint=spec.hint,
                host=_host_class(family, payload["acquisition"]["replacements_used"]),
                pages=int(item.get("pages") or 0),
                files=int(item.get("files") or 0),
                bytes=int(item.get("bytes") or 0),
            )
        )
    lines.extend(
        [
            "",
            "Replacements used: {count} (rows {rows}); mapping {mapping}.".format(
                count=len(replacement_rows),
                rows=", ".join(
                    sorted({str(item["replacement"]) for item in replacement_rows})
                )
                or "none",
                mapping=replacement_map,
            ),
            "A replacement inherits the family code, so the discipline hint and "
            "the seal/open column belong to the code, not to the replacement file.",
            "Sealed floor met: {met} (large pages {pages}/{floor_pages}, distinct "
            "projects {projects}/{floor_projects}).".format(
                met="yes" if payload["seal"]["floor"]["met"] else "no",
                pages=payload["seal"]["floor"]["large_pages"],
                floor_pages=payload["seal"]["floor"]["pages_floor"],
                projects=payload["seal"]["floor"]["distinct_projects"],
                floor_projects=payload["seal"]["floor"]["projects_floor"],
            ),
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("acquire")
    sub.add_parser("characterise")
    sub.add_parser("run")
    sub.add_parser("census")
    sub.add_parser("manifest")
    sub.add_parser("overlays")
    sub.add_parser("all")
    args = parser.parse_args(argv)
    if args.command == "acquire":
        print(json.dumps(acquire(), sort_keys=True))
        return 0
    if args.command == "characterise":
        payload = characterise()
        print(
            json.dumps(
                {
                    "families": len(payload["families"]),
                    "pages": sum(int(item["pages"]) for item in payload["families"].values()),
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "run":
        print(json.dumps(run_pipeline(), sort_keys=True))
        return 0
    if args.command == "census":
        payload = build_census()
        print(
            json.dumps(
                {
                    "seal": payload["seal"],
                    "open_families": {
                        code: {
                            "pages": item.get("pages"),
                            "findings": (item.get("findings") or {}).get("findings"),
                        }
                        for code, item in payload["open_families"].items()
                    },
                    "sealed_guard": payload["sealed_guard"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "manifest":
        payload = build_census()
        write_manifest(payload)
        print(json.dumps({"manifest": str(MANIFEST_PATH)}, sort_keys=True))
        return 0
    if args.command == "overlays":
        payload = build_census()
        print(json.dumps(overlays(payload["seal"]["open_codes"]), sort_keys=True))
        return 0
    if args.command == "all":
        print("acquire:", json.dumps(acquire(), sort_keys=True))
        characterise()
        print("run:", json.dumps(run_pipeline(), sort_keys=True))
        payload = build_census()
        write_manifest(payload)
        print(
            "census:",
            json.dumps(
                {
                    "seal": payload["seal"],
                    "sealed_guard": payload["sealed_guard"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            ),
        )
        print("overlays:", json.dumps(overlays(payload["seal"]["open_codes"]), sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
