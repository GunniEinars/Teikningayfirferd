"""EV-10A unit tests: HEAD classification, redirects, robots, limits and privacy.

Everything here runs against a loopback HTTP server in ``tmp_path``; no real host is
contacted and no real drawing is read. The tests prove the tool's deterministic rules,
not that the public sources serve the files (that is the report's live link check).
"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev10a_link_check as ev10a  # noqa: E402


# ---------------------------------------------------------------------------
# Loopback server
# ---------------------------------------------------------------------------


class _ServerState:
    def __init__(self) -> None:
        self.requests: list[dict[str, object]] = []
        self.offsite_url = "http://localhost:9/x.pdf"

    def reset(self) -> None:
        self.requests.clear()

    def count(self, path: str | None = None) -> int:
        if path is None:
            return len(self.requests)
        return sum(1 for item in self.requests if item["path"] == path)


STATE = _ServerState()


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args) -> None:  # noqa: D401 - silence
        return None

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib naming
        self._handle("HEAD")

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        self._handle("GET")

    def _send(
        self,
        status: int,
        headers: dict[str, str],
        body: bytes = b"",
        declared: int | None = None,
    ) -> None:
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(declared if declared is not None else len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _handle(self, method: str) -> None:
        parsed = urlsplit(self.path)
        path = unquote(parsed.path)
        STATE.requests.append(
            {
                "method": method,
                "path": path,
                "range": self.headers.get("Range"),
            }
        )

        if path == "/robots.txt":
            self._send(200, {"Content-Type": "text/plain"}, b"User-agent: *\nAllow: /\n")
            return
        if path == "/good.pdf":
            if method == "GET":
                self._send(
                    206,
                    {
                        "Content-Type": "application/pdf",
                        "Content-Range": "bytes 0-0/1000",
                    },
                    b"%",
                )
            else:
                self._send(200, {"Content-Type": "application/pdf"}, declared=1000)
            return
        if path == "/space name.pdf":
            self._send(200, {"Content-Type": "application/pdf"}, declared=42)
            return
        if path == "/page.html":
            self._send(200, {"Content-Type": "text/html"}, b"0123456789")
            return
        if path == "/missing.pdf":
            self._send(404, {"Content-Type": "text/html"})
            return
        if path == "/huge.pdf":
            size = ev10a.MAX_FILE_BYTES + 1
            if method == "GET":
                self._send(
                    206,
                    {
                        "Content-Type": "application/pdf",
                        "Content-Range": f"bytes 0-0/{size}",
                    },
                    b"%",
                )
            else:
                self._send(200, {"Content-Type": "application/pdf"}, declared=size)
            return
        if path == "/redirect-offsite.pdf":
            self._send(302, {"Location": STATE.offsite_url})
            return
        if path == "/redirect-same.pdf":
            self._send(302, {"Location": "/good.pdf"})
            return
        if path == "/head-blocked.pdf":
            if method == "HEAD":
                self._send(405, {"Allow": "GET"})
            else:
                self._send(
                    206,
                    {
                        "Content-Type": "application/pdf",
                        "Content-Range": "bytes 0-0/500",
                    },
                    b"%",
                )
            return
        if path == "/forbidden.pdf":
            # A target the robots rule below disallows.
            self._send(200, {"Content-Type": "application/pdf"}, declared=100)
            return
        self._send(404, {"Content-Type": "text/html"})


class _AllowRobots:
    def allowed(self, _url: str) -> bool:
        return True


class _DenyRobots:
    def allowed(self, _url: str) -> bool:
        return False


@pytest.fixture()
def server() -> ThreadingHTTPServer:
    STATE.reset()
    STATE.offsite_url = "http://localhost:9/x.pdf"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def _base(server: ThreadingHTTPServer) -> str:
    host, port = server.server_address[0], server.server_address[1]
    return f"http://{host}:{port}"


def _check(url: str, **kwargs) -> dict:
    kwargs.setdefault("allowed_hosts", {"127.0.0.1"})
    kwargs.setdefault("robots", _AllowRobots())
    kwargs.setdefault("throttle", ev10a._Throttle(interval=0.0))
    return ev10a.check_url(url, **kwargs)


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def test_classifies_pdf_html_missing_and_oversize(server: ThreadingHTTPServer) -> None:
    base = _base(server)
    assert _check(f"{base}/good.pdf")["status_class"] == "ok_pdf"
    assert _check(f"{base}/good.pdf")["bytes"] == 1000
    assert _check(f"{base}/page.html")["status_class"] == "not_pdf"
    assert _check(f"{base}/missing.pdf")["status_class"] == "404"
    assert _check(f"{base}/huge.pdf")["status_class"] == "too_large"


def test_classify_response_order() -> None:
    assert ev10a.classify_response(200, "application/pdf", None) == "size_unknown"
    assert ev10a.classify_response(200, "application/pdf", 10) == "ok_pdf"
    assert ev10a.classify_response(200, "application/pdf", ev10a.MAX_FILE_BYTES + 1) == "too_large"
    assert ev10a.classify_response(200, "text/html", 10) == "not_pdf"
    assert ev10a.classify_response(404, "application/pdf", 10) == "404"
    assert ev10a.classify_response(403, "application/pdf", 10) == "gated_or_login"
    assert ev10a.classify_response(429, "application/pdf", 10) == "gated_or_login"
    assert ev10a.classify_response(503, "application/pdf", 10) == "unreachable"


def test_declared_size_prefers_content_range_total() -> None:
    assert ev10a.declared_size({"content-length": "1", "content-range": "bytes 0-0/1234"}) == 1234
    assert ev10a.declared_size({"content-length": "77"}) == 77
    assert ev10a.declared_size({}) is None


# ---------------------------------------------------------------------------
# Redirects and HEAD fallback
# ---------------------------------------------------------------------------


def test_same_host_redirect_is_followed(server: ThreadingHTTPServer) -> None:
    record = _check(f"{_base(server)}/redirect-same.pdf")
    assert record["status_class"] == "ok_pdf"
    assert record["requests"] == 2
    assert record["redirects"] == 1


def test_offsite_redirect_is_not_followed(server: ThreadingHTTPServer) -> None:
    STATE.offsite_url = "http://localhost:9/x.pdf"
    record = _check(f"{_base(server)}/redirect-offsite.pdf")
    assert record["status_class"] == "offsite_redirect"
    assert record["redirect_host"] == "localhost"
    assert STATE.count("/x.pdf") == 0
    assert record["requests"] == 1


def test_head_rejection_uses_one_byte_range_get(server: ThreadingHTTPServer) -> None:
    record = _check(f"{_base(server)}/head-blocked.pdf")
    assert record["status_class"] == "ok_pdf"
    assert record["bytes"] == 500
    methods = [item["method"] for item in STATE.requests if item["path"] == "/head-blocked.pdf"]
    assert methods == ["HEAD", "GET"]
    range_headers = [
        item["range"] for item in STATE.requests if item["path"] == "/head-blocked.pdf"
    ]
    assert range_headers[-1] == "bytes=0-0"
    assert record["body_bytes"] <= 1


def test_no_body_is_downloaded_on_head(server: ThreadingHTTPServer) -> None:
    record = _check(f"{_base(server)}/good.pdf")
    assert record["status_class"] == "ok_pdf"
    assert record["body_bytes"] == 0
    assert [item["method"] for item in STATE.requests] == ["HEAD"]


def test_literal_space_in_path_is_percent_encoded(server: ThreadingHTTPServer) -> None:
    record = _check(f"{_base(server)}/space name.pdf")
    assert record["status_class"] == "ok_pdf"
    assert record["bytes"] == 42
    assert STATE.count("/space name.pdf") == 1


# ---------------------------------------------------------------------------
# Authority / gating
# ---------------------------------------------------------------------------


def test_disallowed_host_is_never_requested() -> None:
    def _must_not_request(*_args, **_kwargs):
        raise AssertionError("a host outside the allowed list must not be contacted")

    record = ev10a.check_url(
        "https://evil.example/x.pdf",
        allowed_hosts={"127.0.0.1"},
        robots=_AllowRobots(),
        throttle=ev10a._Throttle(interval=0.0),
        request=_must_not_request,
    )
    assert record["status_class"] == "host_not_allowed"
    assert record["requests"] == 0


def test_robots_disallow_makes_no_file_request(server: ThreadingHTTPServer) -> None:
    record = ev10a.check_url(
        f"{_base(server)}/forbidden.pdf",
        allowed_hosts={"127.0.0.1"},
        robots=_DenyRobots(),
        throttle=ev10a._Throttle(interval=0.0),
    )
    assert record["status_class"] == "gated_or_login"
    assert record["detail"] == "robots_disallow"
    assert STATE.count("/forbidden.pdf") == 0


def test_robots_parser_blocks_a_disallowed_path() -> None:
    calls: list[str] = []

    def request(url: str, method: str = "HEAD", **_kwargs):
        calls.append(url)
        assert method == "GET"
        body = b"User-agent: *\nDisallow: /blocked\n"
        return 200, {"content-type": "text/plain"}, body

    robots = ev10a._Robots(
        request=request,
        throttle=ev10a._Throttle(interval=0.0),
        allowed_hosts={"example.is"},
    )
    assert robots.allowed("https://example.is/a.pdf") is True
    assert robots.allowed("https://example.is/blocked/b.pdf") is False
    assert calls == ["https://example.is/robots.txt"]


def test_directory_target_is_needs_reviewer_url_without_request() -> None:
    def _must_not_request(*_args, **_kwargs):
        raise AssertionError("a directory row must not be requested")

    targets = (ev10a.Target("X1", "B", None, "directory", "gardabaer.is"),)
    records = ev10a.run_link_check(
        targets,
        allowed_hosts=ev10a.ALLOWED_HOSTS,
        robots=_AllowRobots(),
        throttle=ev10a._Throttle(interval=0.0),
        request=_must_not_request,
    )
    assert records[0]["status_class"] == "needs_reviewer_url"
    assert records[0]["requests"] == 0


# ---------------------------------------------------------------------------
# Family plan, quotas, budget and privacy
# ---------------------------------------------------------------------------


def _ok(url: str, size: int) -> dict:
    return {
        "cid": "x",
        "section": "A",
        "url": url,
        "host": ev10a.host_of(url),
        "status_class": "ok_pdf",
        "bytes": size,
        "requests": 1,
    }


def test_project_marker_separates_projects_in_one_folder() -> None:
    first = ev10a.project_marker("https://reykjavik.is/sites/default/files/2026-04/16293_a.pdf")
    second = ev10a.project_marker("https://reykjavik.is/sites/default/files/2026-04/16294_b.pdf")
    repeat = ev10a.project_marker("https://reykjavik.is/sites/default/files/2026-04/16293_a.pdf")
    assert first != second
    assert first == repeat


def test_family_plan_is_one_per_project_and_sorted_by_url_hash() -> None:
    records = [
        _ok("https://reykjavik.is/sites/default/files/2026-04/16293_a.pdf", 100),
        _ok("https://reykjavik.is/sites/default/files/2026-04/16294_b.pdf", 200),
        _ok("https://portlavaca.org/wp-content/uploads/2024/09/E26133_pm.pdf", 300),
    ]
    plan = ev10a.plan_families(records)
    assert len(plan) == 3
    assert [row["code"] for row in plan] == ["i2-f01", "i2-f02", "i2-f03"]
    assert sum(row["files"] for row in plan) == 3
    assert sum(row["bytes"] for row in plan) == 600
    text = json.dumps(plan)
    assert "http" not in text
    assert ".pdf" not in text
    assert "16293" not in text


def test_discipline_hint_is_filename_only_and_order_safe() -> None:
    assert ev10a.discipline_hint("https://x.is/grenndarstod-austurberg.pdf") == "landscape"
    assert ev10a.discipline_hint("https://x.is/burdarthol-bitastod.pdf") == "burdarthol"
    assert ev10a.discipline_hint("https://x.is/raflagnir.pdf") == "rafmagn"
    assert ev10a.discipline_hint("https://x.is/loftraestilagnir.pdf") == "loftraesting"


def test_quota_rows_mark_unsatisfied() -> None:
    plan = [
        {"code": "i2-f01", "host": "reykjavik.is", "files": 1, "bytes": 1, "discipline_hint": "civil"},
        {"code": "i2-f02", "host": "portlavaca.org", "files": 1, "bytes": 1, "discipline_hint": "unknown"},
    ]
    rows = {row["row"]: row for row in ev10a.quota_rows(plan)}
    assert rows["civil_landscape"]["planned"] == 1
    assert rows["civil_landscape"]["satisfied"] is False
    assert rows["rafmagn"]["satisfied"] is False
    assert rows["foreign_imperial_mep"]["planned"] == 1
    assert rows["scanned_ocr_lane"]["source"] == "owner_manual_not_url_verifiable"
    assert rows["scanned_ocr_lane"]["required"] is None
    assert rows["scanned_ocr_lane"]["satisfied"] is None
    assert rows["non_drawing_negatives"]["source"] == "existing_intake1_corpus"


def test_budget_statement_counts_plan_against_limits() -> None:
    plan = [{"files": 2, "bytes": 10}, {"files": 1, "bytes": 20}]
    budget = ev10a.budget_statement(plan)
    assert budget["families"] == 2
    assert budget["files"] == 3
    assert budget["bytes"] == 30
    assert budget["satisfied"] is True


def test_build_public_has_no_urls_and_passes_privacy_scan() -> None:
    records = [
        _ok("https://reykjavik.is/sites/default/files/2026-04/16293_a.pdf", 100),
        {
            "cid": "D2",
            "section": "D",
            "url": None,
            "host": "vegagerdin.is",
            "status_class": "needs_reviewer_url",
            "bytes": None,
        },
    ]
    public = ev10a.build_public(records)
    text = json.dumps(public)
    assert "http" not in text
    assert ".pdf" not in text
    assert "2026-04" not in text
    assert public["privacy_scan"] == {}
    assert public["candidates"]["file"] == 1
    assert public["candidates"]["directory"] == 1


# ---------------------------------------------------------------------------
# Candidate table guards (the list itself)
# ---------------------------------------------------------------------------


def test_candidate_table_is_within_authorised_scope() -> None:
    assert {target.section for target in ev10a.CANDIDATES} == {"A", "B", "C", "D", "E"}
    assert len([t for t in ev10a.CANDIDATES if t.section == "A"]) == 9
    assert len([t for t in ev10a.CANDIDATES if t.kind == "file"]) == 13
    for target in ev10a.CANDIDATES:
        assert target.host in ev10a.ALLOWED_HOSTS
        assert target.host not in ev10a.FORBIDDEN_HOSTS
        if target.kind == "file":
            assert target.url
            assert ev10a.site_host(target.url) in ev10a.ALLOWED_HOSTS
        else:
            assert target.url is None


def test_no_forbidden_host_appears_in_any_url() -> None:
    text = " ".join(target.url or "" for target in ev10a.CANDIDATES).lower()
    for host in ev10a.FORBIDDEN_HOSTS:
        assert host not in text
    assert "skjalasafn" not in text
    assert "doffin" not in text
    assert "mercell" not in text
    assert "tendsign" not in text


def test_status_classes_are_public_class_names_only() -> None:
    assert set(ev10a.STATUS_CLASSES) == {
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
    }


def _published_paths() -> list[Path]:
    repo = TOOL_DIR.parents[2]
    paths = [
        repo / "snapshots" / "ev10" / "results_10a.json",
        repo / "docs" / "deepseek" / "reports" / "EV-10A.md",
    ]
    return [path for path in paths if path.exists()]


@pytest.mark.parametrize("path", _published_paths())
def test_published_artefacts_pass_the_privacy_scan(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert "http://" not in text
    assert "https://" not in text
    assert ".pdf" not in text
    assert "C:\\Users" not in text
