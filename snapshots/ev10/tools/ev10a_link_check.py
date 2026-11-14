"""EV-10A — second intake, stage 1: link-check only (no downloads).

Checks the exact candidate URLs listed in ``docs/deepseek/corpus/INTAKE2_SOURCES.md``
sections A-E with HTTP ``HEAD`` (a ``GET`` with ``Range: bytes=0-0`` is used only when a
server rejects ``HEAD``). Nothing is downloaded, no PDF is opened, no directory is
crawled, and no host outside the owner-authorised list is contacted.

Public output (``snapshots/ev10/results_10a.json``) carries counts, host classes and
status classes only. URLs, file names and raw headers stay in a private file under
``%TEMP%\\kilo\\ev10a\\`` which the session never reads back.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.parse
import urllib.robotparser
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

PHASE = "EV-10A"

REPO_ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT_ROOT = REPO_ROOT / "snapshots" / "ev10"
RESULTS_PATH = SNAPSHOT_ROOT / "results_10a.json"
TEMP_ROOT = Path(os.environ.get("TEMP", r"C:\Users\goe\AppData\Local\Temp")) / "kilo" / "ev10a"
PRIVATE_PATH = TEMP_ROOT / "private_link_check.json"

#: Owner-authorised hosts (INTAKE2_SOURCES.md, "Owner authorisation").
ALLOWED_HOSTS = frozenset(
    {
        "reykjavik.is",
        "korpuskoli.reykjavik.is",
        "fundur.reykjavik.is",
        "gardabaer.is",
        "ust.is",
        "vegagerdin.is",
        "oa.mo.gov",
        "portlavaca.org",
    }
)

#: Hosts that must never be contacted (registration, archive, tender systems).
FORBIDDEN_HOSTS = frozenset(
    {
        "skjalasafn.reykjavik.is",
        "borgarvefsja",
        "tendsign",
        "doffin",
        "mercell",
        "ted",
    }
)

MAX_FILE_BYTES = 150 * 1024 * 1024
REQUEST_INTERVAL_S = 1.0
MAX_REDIRECTS = 3
ROBOTS_READ_LIMIT = 100_000
USER_AGENT = "Teikningayfirferd-intake/2.0 (private local testing)"

REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})
STATUS_CLASSES = (
    "ok_pdf",
    "not_pdf",
    "404",
    "gated_or_login",
    "too_large",
    "size_unknown",
    "unreachable",
    "offsite_redirect",
    "host_not_allowed",
    "needs_reviewer_url",
)


# ---------------------------------------------------------------------------
# Candidate table (mirrors INTAKE2_SOURCES.md sections A-E, in document order)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Target:
    cid: str
    section: str
    url: str | None
    kind: str  # "file" or "directory"
    host: str


CANDIDATES: tuple[Target, ...] = (
    # A. Reykjavík tender drawing sets (each a different project/family).
    Target("A1", "A", "https://reykjavik.is/sites/default/files/2026-04/16293_-_bok_3_teikningasett_0.pdf", "file", "reykjavik.is"),
    Target("A2", "A", "https://reykjavik.is/sites/default/files/2026-04/16294_teikningasett.pdf", "file", "reykjavik.is"),
    Target("A3", "A", "https://korpuskoli.reykjavik.is/sites/default/files/2026-08/16314_utbodsbok_3_-_teikningasett.pdf", "file", "korpuskoli.reykjavik.is"),
    Target("A4", "A", "https://korpuskoli.reykjavik.is/sites/default/files/2025-07/teikningasett_-20250515.pdf", "file", "korpuskoli.reykjavik.is"),
    Target("A5", "A", "https://reykjavik.is/sites/default/files/2025-08/utbodsbok_3_-_teikningar.pdf", "file", "reykjavik.is"),
    Target("A6", "A", "https://reykjavik.is/sites/default/files/2023-05/Vi%C3%B0bur%C3%B0aflo%CC%88t%20teikningasett.pdf", "file", "reykjavik.is"),
    Target("A7", "A", "https://reykjavik.is/sites/default/files/2024-06/grenndarstod-thjodhildarstigur_-_utbodsteikningar.pdf", "file", "reykjavik.is"),
    Target("A8", "A", "https://reykjavik.is/sites/default/files/2024-05/grenndarstod-austurberg-einarsnes-langirimi_-_utbodsteikningar-v1.pdf", "file", "reykjavik.is"),
    Target("A9", "A", "https://reykjavik.is/sites/default/files/2023-10/_hrannarstigur-djupgamar_teikningar-2023-10-16-_0.pdf", "file", "reykjavik.is"),
    # B. Garðabær. One exact file; siblings and the project folder are not crawled.
    Target("B1", "B", "https://www.gardabaer.is/media/2021-alftanes-breidumyri-skolpdaelustod/07101-011.E04.001-1-ID-162118-.pdf", "file", "gardabaer.is"),
    Target("B2", "B", None, "directory", "gardabaer.is"),  # sibling sheets in the B1 folder
    Target("B3", "B", None, "directory", "gardabaer.is"),  # Brekkuás project folder
    # C. Umhverfisstofnun. Only A is given as a URL; B and C are "alike" siblings.
    Target("C1", "C", "https://www.ust.is/library/Skrar/Atvinnulif/Starfsleyfi/i-auglysingu/2012/Sagaplast/Sagaplast - Lagnateikning A.pdf", "file", "ust.is"),
    Target("C2", "C", None, "directory", "ust.is"),  # Lagnateikning B and C (no URLs listed)
    # D. Vegagerðin. One exact file; the media tree is not enumerated.
    Target("D1", "D", "https://www.vegagerdin.is/media/2026/06/hringvegur-1-g1-g5-teiknisett-.pdf", "file", "vegagerdin.is"),
    Target("D2", "D", None, "directory", "vegagerdin.is"),  # other teiknisett under /media/
    # E. Foreign imperial MEP. The Missouri bid directory is not crawled.
    Target("E1", "E", None, "directory", "oa.mo.gov"),
    Target("E2", "E", "https://portlavaca.org/wp-content/uploads/2024/09/E26133.00-CoPL-Ann-Street-Lift-Station-Replacement-Project-Manual-for-Bidding-1.pdf", "file", "portlavaca.org"),
)


# ---------------------------------------------------------------------------
# Small pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def host_of(url: str) -> str:
    """Lower-case hostname of ``url`` (no port, no credentials)."""

    return (urllib.parse.urlsplit(url).hostname or "").lower()


def site_host(url: str) -> str:
    """Host class with a leading ``www.`` removed (public class, allow checks)."""

    host = host_of(url)
    return host[4:] if host.startswith("www.") else host


def is_allowed_host(url: str, allowed_hosts: Iterable[str] = ALLOWED_HOSTS) -> bool:
    return site_host(url) in {str(host).lower() for host in allowed_hosts}


def declared_size(headers: Mapping[str, str]) -> int | None:
    """Total size in bytes from ``Content-Range`` or ``Content-Length``."""

    content_range = headers.get("content-range") or ""
    match = re.search(r"/(\d+)\s*$", content_range)
    if match:
        return int(match.group(1))
    length = headers.get("content-length")
    if length is None:
        return None
    try:
        return int(length)
    except (TypeError, ValueError):
        return None


def classify_response(status: int, content_type: str, size: int | None) -> str:
    """Map one HTTP response to a public status class."""

    if status in (404, 410):
        return "404"
    if status in (401, 403, 407, 429):
        return "gated_or_login"
    if status >= 500 or status not in (200, 206):
        return "unreachable"
    if "pdf" not in (content_type or "").lower():
        return "not_pdf"
    if size is None or size <= 0:
        return "size_unknown"
    if size > MAX_FILE_BYTES:
        return "too_large"
    return "ok_pdf"


def project_marker(url: str) -> str:
    """Private grouping key: source folder plus a plausible project number.

    Never published. A four-to-six digit token in the file name wins; a bare
    calendar year (19xx/20xx) is ignored. Without a token the source folder is
    the marker, so files of different projects in one folder stay separate only
    when the file name carries the project number (as the section-A names do).
    """

    parsed = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parsed.path)
    directory, _, name = path.rpartition("/")
    token = ""
    for candidate in re.findall(r"\d{4,6}", name):
        if not re.fullmatch(r"(19|20)\d\d", candidate):
            token = candidate
            break
    return f"{parsed.hostname.lower()}|{directory}|{token}"


DISCIPLINE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    # Electrical first: "raflagnir" contains "lagnir".
    ("rafmagn", ("raf", "rafmagn", "lysing", "ljos", "lighting")),
    ("loftraesting", ("loftraes", "loftraest", "ventil", "kanal")),
    ("lagnir", ("lagn", "pipul", "vatn", "holraesi", "drain", "plumb")),
    ("burdarthol", ("burd", "bitar", "sulur", "structur")),
    ("brunahonnun", ("brun", "slokkv", "fire")),
    ("landscape", ("utivist", "flot", "grenndar", "lod", "landscap", "park")),
    ("civil", ("gotu", "gatur", "veg", "veitu", "stokk", "skolp", "asfalt", "gatna")),
    ("arkitekt", ("arkitekt", "grunnmynd", "utlit", "floor", "plan")),
)


def discipline_hint(url: str) -> str:
    """Coarse, filename-only hint (unverified); never returns a file name."""

    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]).lower()
    for label, tokens in DISCIPLINE_HINTS:
        if any(token in name for token in tokens):
            return label
    return "unknown"


def kind_hint(url: str) -> str:
    """``drawings`` / ``text`` / ``unknown`` from the file name only (unverified)."""

    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]).lower()
    if any(token in name for token in ("teikning", "uppdrat", "uppdratt", "teiknisett", "drawing")):
        return "drawings"
    if any(token in name for token in ("utbodsbok", "verklysing", "spec", "manual", "report")):
        return "text"
    return "unknown"


def plan_families(ok_records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One family per project marker; codes assigned by URL hash, never by quality."""

    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for record in ok_records:
        groups[project_marker(str(record["url"]))].append(record)

    ordered = sorted(
        groups.values(),
        key=lambda items: hashlib.sha256(
            min(str(item["url"]) for item in items).encode("utf-8")
        ).hexdigest(),
    )
    families: list[dict[str, Any]] = []
    for index, items in enumerate(ordered, start=1):
        first = items[0]
        families.append(
            {
                "code": f"i2-f{index:02d}",
                "host": site_host(str(first["url"])),
                "files": len(items),
                "bytes": sum(int(item.get("bytes") or 0) for item in items),
                "discipline_hint": discipline_hint(str(first["url"])),
                "kind_hint": kind_hint(str(first["url"])),
            }
        )
    return families


def quota_rows(plan: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Section-I quotas versus what verified URLs can supply."""

    hints = [str(family.get("discipline_hint") or "unknown") for family in plan]
    foreign = sum(
        1 for family in plan if str(family.get("host")) in {"oa.mo.gov", "portlavaca.org"}
    )
    rows = (
        ("rafmagn", 3, hints.count("rafmagn"), "verified_urls"),
        (
            "lagnir_loftraesting",
            3,
            hints.count("lagnir") + hints.count("loftraesting"),
            "verified_urls",
        ),
        ("burdarthol", 2, hints.count("burdarthol"), "verified_urls"),
        (
            "civil_landscape",
            2,
            hints.count("civil") + hints.count("landscape"),
            "verified_urls",
        ),
        ("foreign_imperial_mep", 2, foreign, "verified_urls"),
        ("scanned_ocr_lane", None, 0, "owner_manual_not_url_verifiable"),
        ("non_drawing_negatives", 2, 0, "existing_intake1_corpus"),
    )
    return [
        {
            "row": name,
            "required": required,
            "planned": planned,
            "satisfied": (None if required is None else planned >= required),
            "source": source,
        }
        for name, required, planned, source in rows
    ]


def budget_statement(plan: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    families = len(plan)
    files = sum(int(family.get("files") or 0) for family in plan)
    total_bytes = sum(int(family.get("bytes") or 0) for family in plan)
    return {
        "families": families,
        "files": files,
        "bytes": total_bytes,
        "limits": {
            "families": 15,
            "files": 100,
            "bytes": 2_500_000_000,
            "bytes_per_file": MAX_FILE_BYTES,
        },
        "satisfied": (
            families <= 15 and files <= 100 and total_bytes <= 2_500_000_000
        ),
    }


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
# Network: HEAD only (plus bounded robots.txt and a 1-byte Range fallback)
# ---------------------------------------------------------------------------


class _Throttle:
    """At most one request per second per host."""

    def __init__(self, interval: float = REQUEST_INTERVAL_S) -> None:
        self.interval = interval
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        now = time.monotonic()
        last = self._last.get(host, 0.0)
        if last and now - last < self.interval:
            time.sleep(self.interval - (now - last))
        self._last[host] = time.monotonic()


def _raw_request(
    url: str,
    method: str = "HEAD",
    extra_headers: Mapping[str, str] | None = None,
    read_limit: int = 0,
    timeout: int = 30,
) -> tuple[int, dict[str, str], bytes]:
    """One HTTP request with no automatic redirect; returns status/headers/body."""

    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ""
    port = parsed.port
    raw_path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    # Some review-researched URLs carry literal spaces; http.client rejects them.
    path = urllib.parse.quote(raw_path, safe="/%:@!$&'()*+,;=-._~")
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if extra_headers:
        headers.update(extra_headers)

    if parsed.scheme == "https":
        connection: http.client.HTTPConnection = http.client.HTTPSConnection(
            host, port, timeout=timeout, context=ssl.create_default_context()
        )
    else:
        connection = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        connection.request(method, path, headers=headers)
        response = connection.getresponse()
        status = int(response.status)
        response_headers = {
            str(name).lower(): str(value) for name, value in response.getheaders()
        }
        body = response.read(read_limit) if read_limit > 0 else b""
        return status, response_headers, body
    finally:
        connection.close()


class _Robots:
    """robots.txt honoured per origin; unreachable robots is not a block."""

    def __init__(
        self,
        request: Callable[..., tuple[int, dict[str, str], bytes]] = _raw_request,
        throttle: _Throttle | None = None,
        allowed_hosts: Iterable[str] = ALLOWED_HOSTS,
    ) -> None:
        self._request = request
        self._throttle = throttle or _Throttle()
        self._allowed = {str(host).lower() for host in allowed_hosts}
        self._cache: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def allowed(self, url: str) -> bool:
        parsed = urllib.parse.urlsplit(url)
        host = site_host(url)
        if host not in self._allowed:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._cache:
            parser: urllib.robotparser.RobotFileParser | None = None
            self._throttle.wait(host)
            try:
                status, _headers, body = self._request(
                    f"{origin}/robots.txt",
                    "GET",
                    read_limit=ROBOTS_READ_LIMIT,
                )
                if status == 200:
                    parser = urllib.robotparser.RobotFileParser()
                    parser.parse(body.decode("utf-8", errors="replace").splitlines())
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


def _exception_class(error: BaseException) -> str:
    if isinstance(error, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(error, socket.gaierror):
        return "dns"
    if isinstance(error, ssl.SSLError):
        return "tls"
    if isinstance(error, OSError):
        return "connection"
    return "other"


def check_url(
    url: str,
    *,
    cid: str = "",
    section: str = "",
    allowed_hosts: Iterable[str] = ALLOWED_HOSTS,
    robots: _Robots | None = None,
    throttle: _Throttle | None = None,
    request: Callable[..., tuple[int, dict[str, str], bytes]] = _raw_request,
) -> dict[str, Any]:
    """Classify one URL without downloading its body."""

    allowed = {str(host).lower() for host in allowed_hosts}
    robots = robots or _Robots(request=request, throttle=throttle, allowed_hosts=allowed)
    throttle = throttle or _Throttle()
    record: dict[str, Any] = {
        "cid": cid,
        "section": section,
        "url": url,
        "host": site_host(url),
        "status_class": "unreachable",
        "http_status": None,
        "content_type": "",
        "bytes": None,
        "requests": 0,
        "redirects": 0,
        "body_bytes": 0,
        "detail": "",
    }

    if site_host(url) not in allowed:
        record["status_class"] = "host_not_allowed"
        record["detail"] = "host_not_allowed"
        return record

    if not robots.allowed(url):
        record["status_class"] = "gated_or_login"
        record["detail"] = "robots_disallow"
        return record

    current = url
    method = "HEAD"
    extra_headers: dict[str, str] = {}
    redirects = 0
    while True:
        if site_host(current) not in allowed:
            record["status_class"] = "offsite_redirect"
            record["detail"] = "redirect_left_allowed_hosts"
            return record
        throttle.wait(host_of(current))
        try:
            status, headers, body = request(
                current,
                method,
                extra_headers=extra_headers,
                read_limit=1 if method == "GET" else 0,
            )
        except Exception as error:  # noqa: BLE001 - class only, no raw message
            record["status_class"] = "unreachable"
            record["detail"] = _exception_class(error)
            record["requests"] += 1
            return record

        record["requests"] += 1
        record["body_bytes"] += len(body)
        record["http_status"] = status

        if status in REDIRECT_CODES:
            location = headers.get("location") or ""
            if not location:
                record["status_class"] = "unreachable"
                record["detail"] = "redirect_without_location"
                return record
            target = urllib.parse.urljoin(current, location)
            redirects += 1
            record["redirects"] = redirects
            if site_host(target) not in allowed:
                record["status_class"] = "offsite_redirect"
                record["detail"] = "redirect_left_allowed_hosts"
                record["redirect_host"] = site_host(target)
                return record
            if redirects > MAX_REDIRECTS:
                record["status_class"] = "unreachable"
                record["detail"] = "too_many_redirects"
                return record
            current = target
            method = "HEAD"
            extra_headers = {}
            continue

        if status in (405, 501) and method == "HEAD":
            method = "GET"
            extra_headers = {"Range": "bytes=0-0"}
            continue

        record["content_type"] = headers.get("content-type", "")
        record["bytes"] = declared_size(headers)
        record["status_class"] = classify_response(
            status, record["content_type"], record["bytes"]
        )
        return record


# ---------------------------------------------------------------------------
# Run and public payload
# ---------------------------------------------------------------------------


def _directory_record(target: Target) -> dict[str, Any]:
    return {
        "cid": target.cid,
        "section": target.section,
        "url": None,
        "host": target.host,
        "status_class": "needs_reviewer_url",
        "http_status": None,
        "content_type": "",
        "bytes": None,
        "requests": 0,
        "redirects": 0,
        "body_bytes": 0,
        "detail": "directory_not_crawled",
    }


def run_link_check(
    targets: Sequence[Target] = CANDIDATES,
    *,
    allowed_hosts: Iterable[str] = ALLOWED_HOSTS,
    robots: _Robots | None = None,
    throttle: _Throttle | None = None,
    request: Callable[..., tuple[int, dict[str, str], bytes]] = _raw_request,
) -> list[dict[str, Any]]:
    """Check every file target; directory targets become ``needs_reviewer_url``."""

    allowed = {str(host).lower() for host in allowed_hosts}
    robots = robots or _Robots(request=request, throttle=throttle, allowed_hosts=allowed)
    throttle = throttle or _Throttle()
    records: list[dict[str, Any]] = []
    for target in targets:
        if target.kind != "file" or not target.url:
            records.append(_directory_record(target))
            continue
        records.append(
            check_url(
                target.url,
                cid=target.cid,
                section=target.section,
                allowed_hosts=allowed,
                robots=robots,
                throttle=throttle,
                request=request,
            )
        )
    return records


def build_public(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Counts, host classes and status classes only (no URLs, no file names)."""

    status_counts = Counter(str(record["status_class"]) for record in records)
    host_counts = Counter(str(record["host"]) for record in records)
    host_status: dict[str, dict[str, int]] = defaultdict(dict)
    for record in records:
        counts = host_status[str(record["host"])]
        status = str(record["status_class"])
        counts[status] = counts.get(status, 0) + 1

    ok_records = [record for record in records if record["status_class"] == "ok_pdf"]
    plan = plan_families(ok_records)
    public = {
        "phase": PHASE,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidates": {
            "total": len(records),
            "file": sum(1 for record in records if record["status_class"] != "needs_reviewer_url"),
            "directory": sum(
                1 for record in records if record["status_class"] == "needs_reviewer_url"
            ),
        },
        "status_counts": dict(sorted(status_counts.items())),
        "host_counts": dict(sorted(host_counts.items())),
        "host_status_counts": {
            host: dict(sorted(counts.items())) for host, counts in sorted(host_status.items())
        },
        "per_candidate": [
            {
                "id": str(record["cid"]),
                "section": str(record["section"]),
                "host": str(record["host"]),
                "status": str(record["status_class"]),
                "bytes": record["bytes"],
                "redirect_host": record.get("redirect_host"),
            }
            for record in records
        ],
        "planned_families": plan,
        "budget": budget_statement(plan),
        "quota_rows": quota_rows(plan),
    }
    public["privacy_scan"] = privacy_scan(public)
    return public


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results",
        type=Path,
        default=RESULTS_PATH,
        help="public results path (counts, classes only)",
    )
    parser.add_argument(
        "--private",
        type=Path,
        default=PRIVATE_PATH,
        help="private working file (contains URLs; never published)",
    )
    args = parser.parse_args(argv)

    records = run_link_check()
    public = build_public(records)
    _write_json(args.private, {"phase": PHASE, "records": records})
    _write_json(args.results, public)

    print(f"{PHASE}: {len(records)} candidates checked (HEAD only)")
    print(f"status classes: {public['status_counts']}")
    print(f"planned families: {len(public['planned_families'])}")
    print(f"privacy scan: {public['privacy_scan']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
