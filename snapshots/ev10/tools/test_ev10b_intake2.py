"""EV-10B unit tests: host allow-list, streamed cap, redirects, replacements,
sealed output guard and privacy. Everything runs against a loopback HTTP server
or on synthetic payloads; no real host is contacted and no real drawing is read.
The tests prove the tool's deterministic rules, not that the public sources
serve the files (that is the report's live acquisition).
"""

from __future__ import annotations

import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev10b_intake2 as ev10b  # noqa: E402


# ---------------------------------------------------------------------------
# Loopback server
# ---------------------------------------------------------------------------


class _State:
    def __init__(self) -> None:
        self.requests: list[str] = []


STATE = _State()
PDF_BODY = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args) -> None:  # noqa: D401 - silence
        return None

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib naming
        self._handle("HEAD")

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        self._handle("GET")

    def _send(self, status: int, headers: dict[str, str], body: bytes = b"") -> None:
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _handle(self, method: str) -> None:  # noqa: ANN001
        STATE.requests.append(self.path)
        path = self.path
        if path == "/robots.txt":
            self._send(200, {"Content-Type": "text/plain"}, b"User-agent: *\nAllow: /\n")
        elif path == "/ok.pdf":
            self._send(200, {"Content-Type": "application/pdf"}, PDF_BODY)
        elif path == "/html":
            self._send(200, {"Content-Type": "text/html; charset=utf-8"}, b"<html></html>")
        elif path == "/notpdf":
            self._send(200, {"Content-Type": "application/pdf"}, b"<html>no pdf</html>")
        elif path == "/offsite":
            self._send(302, {"Location": "http://example.invalid/x.pdf"}, b"")
        elif path == "/same":
            self._send(302, {"Location": "/ok.pdf"}, b"")
        elif path == "/head405":
            if method == "HEAD":
                self._send(405, {"Content-Type": "text/plain"}, b"")
            else:
                self._send(200, {"Content-Type": "application/pdf"}, PDF_BODY)
        elif path == "/stream":
            # No Content-Length: the client stops at its own cap.
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Connection", "close")
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(b"%PDF-1.4\n" + b"x" * 5000)
                self.close_connection = True
        else:
            self._send(404, {"Content-Type": "text/plain"}, b"missing")


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd
    finally:
        httpd.shutdown()
        thread.join(timeout=5)


def _base(server: ThreadingHTTPServer) -> str:
    host, port = server.server_address
    return f"http://{host}:{port}"


class _AllowRobots:
    def allowed(self, _url: str) -> bool:
        return True


def _tracker(server: ThreadingHTTPServer) -> dict:
    return {
        "opener": ev10b._opener({"127.0.0.1"}),
        "throttle": ev10b._Throttle(0.0),
        "allowed": {"127.0.0.1"},
    }


# ---------------------------------------------------------------------------
# Host allow-list
# ---------------------------------------------------------------------------


def test_authorised_sites_and_www_transport_prefix() -> None:
    assert ev10b.is_allowed_site("https://reykjavik.is/x.pdf")
    assert ev10b.is_allowed_site("https://www.gardabaer.is/x.pdf")
    assert ev10b.is_allowed_site("https://korpuskoli.reykjavik.is/x.pdf")
    assert ev10b.is_allowed_site("https://oa.mo.gov/x.pdf")


def test_forbidden_and_unlisted_hosts_are_refused() -> None:
    assert not ev10b.is_allowed_site("https://portlavaca.org/x.pdf")
    assert not ev10b.is_allowed_site("https://portlavaca.gov/x.pdf")
    assert not ev10b.is_allowed_site("https://skjalasafn.reykjavik.is/x.pdf")
    assert not ev10b.is_allowed_site("https://example.invalid/x.pdf")
    assert not ev10b.is_allowed_host("https://fundur.reykjavik.is/x.pdf")


def test_request_url_percent_encodes_a_literal_space() -> None:
    raw = "https://www.ust.is/library/Skrar/Sagaplast - Lagnateikning A.pdf"
    encoded = ev10b.request_url(raw)
    assert encoded.startswith("https://www.ust.is/library/Skrar/")
    assert encoded.endswith("Sagaplast%20-%20Lagnateikning%20A.pdf")


def test_disallowed_host_is_not_requested(server: ThreadingHTTPServer) -> None:
    STATE.requests.clear()
    target = Path(str(server.server_address)) / "never.pdf"
    result = ev10b._stream_get(
        _base(server) + "/ok.pdf",
        target,
        1024,
        ev10b._Throttle(0.0),
        ev10b._opener({"example.invalid"}),
        {"example.invalid"},
    )
    assert result["error_class"] == "host_not_allowed"
    assert STATE.requests == []


# ---------------------------------------------------------------------------
# HEAD, streamed GET, cap and redirects
# ---------------------------------------------------------------------------


def test_head_accepts_pdf_and_rejects_html(server: ThreadingHTTPServer) -> None:
    tracker = _tracker(server)
    ok = ev10b._head(
        _base(server) + "/ok.pdf",
        _AllowRobots(),
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert ok["ok"] is True
    assert ok["declared_bytes"] == len(PDF_BODY)
    html = ev10b._head(
        _base(server) + "/html",
        _AllowRobots(),
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert html["ok"] is False
    assert html["error_class"] == "not_pdf"


def test_head_405_falls_through_to_get(server: ThreadingHTTPServer) -> None:
    tracker = _tracker(server)
    head = ev10b._head(
        _base(server) + "/head405",
        _AllowRobots(),
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert head["ok"] is True
    result = ev10b._stream_get(
        _base(server) + "/head405",
        Path(str(server.server_address)) / "405.pdf",
        10_000,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is True


def test_streamed_get_accepts_a_pdf(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    tracker = _tracker(server)
    target = tmp_path / "ok.pdf"
    result = ev10b._stream_get(
        _base(server) + "/ok.pdf",
        target,
        10_000,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is True
    assert target.read_bytes() == PDF_BODY
    assert len(result["sha256"]) == 64


def test_streamed_get_aborts_at_the_cap(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    tracker = _tracker(server)
    target = tmp_path / "big.pdf"
    result = ev10b._stream_get(
        _base(server) + "/stream",
        target,
        1024,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is False
    assert result["error_class"] == "byte_limit"
    assert not target.exists()
    assert not target.with_suffix(target.suffix + ".part").exists()


def test_declared_oversize_is_refused_before_body(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    tracker = _tracker(server)
    target = tmp_path / "declared.pdf"
    result = ev10b._stream_get(
        _base(server) + "/ok.pdf",
        target,
        8,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is False
    assert result["error_class"] == "byte_limit"
    assert not target.exists()


def test_offsite_redirect_is_not_followed(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    STATE.requests.clear()
    tracker = _tracker(server)
    result = ev10b._stream_get(
        _base(server) + "/offsite",
        tmp_path / "offsite.pdf",
        10_000,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is False
    assert result["error_class"] == "offsite_redirect"
    assert "/x.pdf" not in STATE.requests


def test_same_site_redirect_is_followed(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    tracker = _tracker(server)
    result = ev10b._stream_get(
        _base(server) + "/same",
        tmp_path / "same.pdf",
        10_000,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is True


def test_non_pdf_signature_is_refused(server: ThreadingHTTPServer, tmp_path: Path) -> None:
    tracker = _tracker(server)
    target = tmp_path / "notpdf.pdf"
    result = ev10b._stream_get(
        _base(server) + "/notpdf",
        target,
        10_000,
        tracker["throttle"],
        tracker["opener"],
        tracker["allowed"],
    )
    assert result["ok"] is False
    assert result["error_class"] == "not_pdf"
    assert not target.exists()


# ---------------------------------------------------------------------------
# Wrong-content rule, replacement order and the sealed floor
# ---------------------------------------------------------------------------


def test_wrong_content_is_a_count_only_conjunction() -> None:
    assert ev10b.wrong_content_class(0, 0) == "unreadable_pdf"
    assert ev10b.wrong_content_class(1, 0) == "tiny_not_drawing"
    assert ev10b.wrong_content_class(2, 0) == "tiny_not_drawing"
    # One-page large-format drawings and longer mostly-A4 sets both pass.
    assert ev10b.wrong_content_class(1, 1) is None
    assert ev10b.wrong_content_class(2, 1) is None
    assert ev10b.wrong_content_class(10, 0) is None
    assert ev10b.wrong_content_class(10, 5) is None


def test_replacements_are_assigned_in_order_and_exhaust() -> None:
    resolved = ev10b.replacement_order(["i2-f08", "i2-f09", "i2-f07", "i2-f13"])
    assert [row for _code, row, _url in resolved] == ["A2", "A9", "A7", "none"]
    assert resolved[-1][2] is None


def test_floor_rule_adds_sealed_codes_until_met() -> None:
    large = {spec.code: 0 for spec in ev10b.LISTED_FAMILIES}
    for code in ("i2-f02", "i2-f03", "i2-f08", "i2-f09", "i2-f11"):
        large[code] = 20
    large["i2-f14"] = 60
    overlaps = {
        spec.code: {"sheet_numbers": set(), "project_numbers": set()}
        for spec in ev10b.LISTED_FAMILIES
    }
    decision = ev10b.floor_decision(large, overlaps)
    assert decision["added_codes"] == ["i2-f14"]
    assert decision["met"] is True
    assert decision["large_pages"] == 160


def test_floor_rule_merges_families_sharing_identifiers() -> None:
    large = {spec.code: 40 for spec in ev10b.LISTED_FAMILIES}
    overlaps = {
        spec.code: {"sheet_numbers": set(), "project_numbers": set()}
        for spec in ev10b.LISTED_FAMILIES
    }
    overlaps["i2-f02"]["project_numbers"] = {"P-1"}
    overlaps["i2-f03"]["project_numbers"] = {"P-1"}
    decision = ev10b.floor_decision(large, overlaps)
    assert decision["distinct_projects"] == 4
    assert decision["met"] is True
    assert decision["added_codes"] == []


# ---------------------------------------------------------------------------
# Sealed output guard and privacy
# ---------------------------------------------------------------------------


def _valid_public_payload() -> dict:
    return {
        "seal": {"sealed_codes": ["i2-f02"], "open_codes": ["i2-f01"]},
        "acquisition": {
            "per_family": {
                "i2-f02": {
                    "files": 1,
                    "bytes": 10,
                    "pages": 3,
                    "native_pages": 3,
                    "raster_pages": 0,
                    "large_pages": 3,
                    "page_size_classes": {"A1": 3},
                    "status": "completed",
                }
            }
        },
        "open_families": {"i2-f01": {"pages": 3}},
        "overlap": {"pairs": [{"a": "i2-f02", "b": "i2-f01", "sheet_numbers": 1}]},
    }


def test_sealed_guard_accepts_allowed_fields() -> None:
    payload = _valid_public_payload()
    assert ev10b.sealed_public_violations(payload, ["i2-f02"]) == []


def test_sealed_guard_rejects_extra_per_family_metrics() -> None:
    payload = _valid_public_payload()
    payload["acquisition"]["per_family"]["i2-f02"]["identity_drawing_pages"] = {}
    assert ev10b.sealed_public_violations(payload, ["i2-f02"])


def test_sealed_guard_rejects_a_sealed_code_under_open_families() -> None:
    payload = _valid_public_payload()
    payload["open_families"]["i2-f02"] = {"pages": 3}
    assert ev10b.sealed_public_violations(payload, ["i2-f02"])


def test_privacy_scan_flags_urls_paths_and_pdf_names() -> None:
    assert ev10b.privacy_scan({"a": "https://example.is/x.pdf"})
    assert ev10b.privacy_scan({"a": r"C:\temp\x"})
    assert ev10b.privacy_scan({"a": "drawing.pdf"})
    assert ev10b.privacy_scan({"a": 3, "b": "rule R-D1"}) == {}


def test_published_artefacts_pass_the_guard_and_privacy_scan() -> None:
    if not ev10b.RESULTS_PATH.exists():
        pytest.skip("results_10b.json not produced yet")
    payload = json.loads(ev10b.RESULTS_PATH.read_text(encoding="utf-8"))
    sealed = payload["seal"]["sealed_codes"]
    assert ev10b.sealed_public_violations(payload, sealed) == []
    assert payload["sealed_guard"]["clean"] is True
    assert ev10b.privacy_scan(payload) == {}
    if ev10b.MANIFEST_PATH.exists():
        text = ev10b.MANIFEST_PATH.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text)
        assert ".pdf" not in text.lower()
        assert "drawing-corpus" not in text.lower()
        assert "\\" not in text
