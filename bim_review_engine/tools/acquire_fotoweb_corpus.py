#!/usr/bin/env python3
"""Acquire a public FotoWeb drawing corpus for generalization work.

This is development/qualification tooling, not production analysis. It uses the
public Skjalasafn Reykjavíkur FotoWeb API to discover drawings by archive case
(BM-Númer / metadata field 209) and to request the public ORIGINAL rendition
through FotoWeb's documented background-task download workflow.

Usage:
    python tools/acquire_fotoweb_corpus.py --out <corpus-root> \
        --cases 732-91,123-64,USK24020089 ...

The archive's public terms page states that access to documents is granted
subject to the condition that the works are not published, copied, distributed
or otherwise used without the author's consent. Therefore originals are stored
outside the Git repository and must never be committed or redistributed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://skjalasafn.reykjavik.is"
ARCHIVE_ID = "5004"
ARCHIVE_NAME = "Séruppdrættir"
ARCHIVE_PATH = f"/fotoweb/archives/{ARCHIVE_ID}-{urllib.parse.quote(ARCHIVE_NAME)}"
USER_AGENT = "Teikningayfirferd-corpus-qualification/1.0 (offline development; public archive)"
TERMS = (
    "Skjalasafn Reykjavíkur public terms: access is granted subject to the "
    "condition that the works are not published, copied, distributed or "
    "otherwise used without the author's consent. Originals are kept outside Git."
)


class FetchError(RuntimeError):
    pass


def _request(url: str, *, accept: str = "application/json", data: bytes | None = None,
             content_type: str | None = None, timeout: int = 90) -> tuple[bytes, dict]:
    headers = {"Accept": accept, "User-Agent": USER_AGENT}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                return body, dict(resp.headers)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (429, 500, 502, 503, 504):
                raise FetchError(f"{exc.code} for {url}") from exc
            time.sleep(2.0 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            time.sleep(2.0 * (attempt + 1))
    raise FetchError(f"failed {url}: {last}")


def _json(url: str) -> dict:
    body, _ = _request(url)
    return json.loads(body.decode("utf-8"))


def search_case(case: str, *, page_delay: float = 0.35) -> list[dict]:
    """Return every asset whose metadata field 209 equals *case*."""
    query = urllib.parse.quote(f"209:{case}")
    url = f"{BASE}{ARCHIVE_PATH}/?q={query}"
    assets: list[dict] = []
    seen: set[str] = set()
    page = 0
    while True:
        data = _json(url)
        if page == 0:
            rows = data.get("assets", {}).get("data") or []
            paging = data.get("assets", {}).get("paging") or {}
            total = data.get("assetCount")
        else:
            rows = data.get("data") or []
            paging = data.get("paging") or {}
            total = None
        for row in rows:
            href = row.get("href")
            if href and href not in seen:
                seen.add(href)
                assets.append(row)
        nxt = paging.get("next")
        if not nxt or not rows:
            break
        page += 1
        url = BASE + nxt
        time.sleep(page_delay)
    if total is not None and total != len(assets):
        # Pagination should return the complete set; record the discrepancy.
        print(f"  ! case {case}: archive count {total}, retrieved {len(assets)}", file=sys.stderr)
    return assets


def _asset_rendition_href(asset: dict) -> str:
    href = asset["href"]
    if not href.endswith(".info"):
        raise FetchError(f"unexpected asset href {href}")
    return href + "/__renditions/ORIGINAL"


def download_batch(assets: list[dict], *, poll_timeout: int = 600) -> tuple[bytes, bool]:
    """Request one public download and return (bytes, is_zip).

    FotoWeb returns a ZIP package for multi-asset requests but a single PDF for
    a one-asset request, so callers must not assume ZIP.
    """
    payload = json.dumps(
        {"request": {"assets": [{"href": _asset_rendition_href(a)} for a in assets]}}
    ).encode("utf-8")
    body, headers = _request(
        f"{BASE}/fotoweb/me/background-tasks/",
        data=payload,
        content_type="application/vnd.fotoware.download-request+json",
        timeout=90,
    )
    location = headers.get("Location") or headers.get("location")
    if not location:
        raise FetchError(f"download task did not return Location: {body[:300]!r}")
    if not location.startswith("http"):
        location = BASE + location
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        status_body, _ = _request(
            location, accept="application/vnd.fotoware.download-status+json"
        )
        status = json.loads(status_body.decode("utf-8"))
        job = status.get("job") or {}
        state = job.get("status")
        if state in ("done", "notified"):
            result = job.get("result") or {}
            package = result.get("package") or {}
            href = package.get("href")
            is_zip = bool(href)
            if not href:
                files = result.get("files") or []
                if len(files) == 1:
                    href = files[0].get("href")
                else:
                    raise FetchError("download task finished without a package")
            if not href.startswith("http"):
                href = BASE + href
            data, _ = _request(
                href,
                accept="application/zip" if is_zip else "application/pdf",
                timeout=600,
            )
            return data, is_zip
        if state not in ("pending", "inProgress", None):
            raise FetchError(f"download task failed: {status}")
        time.sleep(max(1.0, float((status.get("job", {}).get("updates") or {}).get("frequency", 1)) / 1000.0))
    raise FetchError("download task timed out")


def safe_extract(zip_bytes: bytes, target: Path) -> list[Path]:
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with zipfile.ZipFile(__import__("io").BytesIO(zip_bytes)) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if name.endswith("/"):
                continue
            parts = [p for p in name.split("/") if p not in ("", ".", "..")]
            if not parts:
                continue
            dest = target.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(dest, "wb") as out:
                out.write(src.read())
            written.append(dest)
    return written


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_pages(path: Path) -> int | None:
    try:
        import fitz  # PyMuPDF
        with fitz.open(path) as doc:
            return doc.page_count
    except Exception:
        return None


def _clean(value) -> str:
    return (value or "").strip()


@dataclass
class SetResult:
    set_id: str
    case: str
    assets: list[dict] = field(default_factory=list)
    files: list[dict] = field(default_factory=list)
    skipped: bool = False
    reason: str = ""


def acquire_set(case: str, out: Path, *, max_assets: int, max_set_bytes: int,
                total_budget_bytes: int, used_bytes: int, force: bool) -> SetResult:
    set_id = "case-" + case.replace("/", "_").replace("\\", "_")
    assets = search_case(case)
    result = SetResult(set_id=set_id, case=case, assets=assets)
    if not assets:
        result.reason = "no assets"
        return result
    if len(assets) > max_assets:
        result.skipped = True
        result.reason = f"{len(assets)} assets exceeds --max-assets {max_assets}"
        return result
    declared = sum(int(a.get("filesize") or 0) for a in assets)
    if declared > max_set_bytes:
        result.skipped = True
        result.reason = f"declared {declared} bytes exceeds --max-set-bytes {max_set_bytes}"
        return result
    if used_bytes + declared > total_budget_bytes:
        result.skipped = True
        result.reason = "total corpus budget would be exceeded"
        return result

    set_dir = out / "originals" / set_id
    manifest_path = out / "manifests" / f"{set_id}.json"
    if manifest_path.exists() and not force:
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            ok = all((set_dir / f["filename"]).exists() for f in existing.get("files", []))
            if ok:
                result.files = existing.get("files", [])
                print(f"  = {set_id}: already present ({len(result.files)} files)")
                return result
        except Exception:
            pass

    print(f"  + {set_id}: {len(assets)} assets, {declared / 1024 / 1024:.1f} MiB declared")
    set_dir.mkdir(parents=True, exist_ok=True)
    if force:
        for old in set_dir.glob("*.pdf"):
            old.unlink()

    # Keep request batches modest to respect the public service.
    batch_size = 10
    for start in range(0, len(assets), batch_size):
        batch = assets[start:start + batch_size]
        payload, is_zip = download_batch(batch)
        if is_zip:
            safe_extract(payload, set_dir)
        else:
            if len(batch) != 1:
                raise FetchError("single-file download returned for a multi-asset request")
            dest = set_dir / batch[0]["filename"]
            dest.write_bytes(payload)
        print(f"    downloaded {start + len(batch)}/{len(assets)}")
        time.sleep(0.6)

    by_name = {a["filename"]: a for a in assets}
    for path in sorted(set_dir.glob("*.pdf")):
        if path.name not in by_name:
            continue
        asset = by_name[path.name]
        meta = asset.get("metadata") or {}
        pages = pdf_pages(path)
        info = {
            "filename": path.name,
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
            "declared_bytes": int(asset.get("filesize") or 0),
            "pages": pages,
            "archive_pages": (asset.get("attributes") or {}).get("documentattributes", {}).get("pages"),
            "discipline": _clean((meta.get("205") or {}).get("value")),
            "case": _clean((meta.get("209") or {}).get("value")),
            "land_number": _clean((meta.get("202") or {}).get("value")),
            "address": _clean((meta.get("210") or {}).get("value")),
            "building": _clean((meta.get("212") or {}).get("value")),
            "source_href": asset.get("href"),
        }
        result.files.append(info)

    result.files.sort(key=lambda f: f["filename"])
    disciplines = sorted({f["discipline"] for f in result.files if f["discipline"]})
    manifest = {
        "set_id": set_id,
        "case": case,
        "source": {
            "archive": "Skjalasafn Reykjavíkur",
            "archive_id": ARCHIVE_ID,
            "archive_name": ARCHIVE_NAME,
            "search": f"metadata 209 = {case}",
            "base_url": BASE + ARCHIVE_PATH + "/",
        },
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "terms": TERMS,
        "land_number": next((f["land_number"] for f in result.files if f["land_number"]), ""),
        "address": next((f["address"] for f in result.files if f["address"]), ""),
        "building": next((f["building"] for f in result.files if f["building"]), ""),
        "disciplines": disciplines,
        "asset_count": len(assets),
        "file_count": len(result.files),
        "declared_bytes": declared,
        "actual_bytes": sum(f["bytes"] for f in result.files),
        "files": result.files,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cases", required=True, help="comma-separated archive case ids")
    parser.add_argument("--max-assets", type=int, default=40)
    parser.add_argument("--max-set-bytes", type=int, default=250 * 1024 * 1024)
    parser.add_argument("--total-budget-bytes", type=int, default=3 * 1024 * 1024 * 1024)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    out: Path = args.out
    (out / "originals").mkdir(parents=True, exist_ok=True)
    (out / "manifests").mkdir(parents=True, exist_ok=True)

    cases = [c.strip() for c in args.cases.split(",") if c.strip()]
    used = 0
    index = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "archive": "Skjalasafn Reykjavíkur",
            "archive_id": ARCHIVE_ID,
            "archive_name": ARCHIVE_NAME,
            "base_url": BASE + ARCHIVE_PATH + "/",
        },
        "terms": TERMS,
        "sets": [],
    }
    for case in cases:
        try:
            result = acquire_set(
                case, out,
                max_assets=args.max_assets,
                max_set_bytes=args.max_set_bytes,
                total_budget_bytes=args.total_budget_bytes,
                used_bytes=used,
                force=args.force,
            )
        except Exception as exc:  # keep acquiring the remaining sets
            print(f"  ! {case}: {exc}", file=sys.stderr)
            index["sets"].append({"case": case, "set_id": "case-" + case, "error": str(exc)})
            continue
        used += sum(f["bytes"] for f in result.files)
        index["sets"].append({
            "case": case,
            "set_id": result.set_id,
            "skipped": result.skipped,
            "reason": result.reason,
            "file_count": len(result.files),
            "bytes": sum(f["bytes"] for f in result.files),
            "disciplines": sorted({f["discipline"] for f in result.files if f["discipline"]}),
        })
    index["total_bytes"] = used
    index_path = out / "manifests" / "corpus-index.json"
    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {index_path} ({used / 1024 / 1024:.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
