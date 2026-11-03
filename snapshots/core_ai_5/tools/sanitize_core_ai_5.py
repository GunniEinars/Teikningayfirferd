"""Sanitize CORE-AI-5 evaluation results before they enter Git.

Raw results are written outside the repository. This script replaces drawing
identifiers with stable aliases, removes absolute paths and redacts long hex
page/hash identifiers. It never adds content.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

DRAWING_RE = re.compile(r"\b[A-Z]{1,3}\d{2,4}\.\d{3}\b")
HEX_RE = re.compile(r"\b[0-9a-f]{32,}\b", re.I)
WINDOWS_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"',;)]+")
POSIX_PATH_RE = re.compile(r"/(?:Users|home|tmp|var)/[^\s\"',;)]+")
RUN_PATH_RE = re.compile(r"(?:[A-Za-z]:\\[^\n\"]*?)(?:core_ai_[0-9][^\s\"']*)")


def build_mapping(paths: list[Path]) -> dict[str, str]:
    found: set[str] = set()
    for path in paths:
        text = path.read_text(encoding="utf-8")
        found.update(DRAWING_RE.findall(text))
    return {value: f"DWG-{index:03d}" for index, value in enumerate(sorted(found), start=1)}


def sanitize_value(value, mapping: dict[str, str], path_map: dict[str, str]):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in {"source_root"}:
                out[key] = "<isolated-source-root>"
            elif key in {"page_uid", "page_uid_source", "page_uid_target"}:
                out[key] = "<page-uid>"
            elif key in {"content_sha256", "expected_sha256", "actual_sha256"}:
                out[key] = "<sha256>"
            else:
                out[key] = sanitize_value(item, mapping, path_map)
        return out
    if isinstance(value, list):
        return [sanitize_value(item, mapping, path_map) for item in value]
    if isinstance(value, str):
        text = value
        for source, alias in mapping.items():
            text = re.sub(re.escape(source), alias, text)
        for source, alias in path_map.items():
            text = text.replace(source, alias)
        text = WINDOWS_PATH_RE.sub("<path>", text)
        text = POSIX_PATH_RE.sub("<path>", text)
        text = HEX_RE.sub("<hex-id>", text)
        return text
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    inputs = [Path(item) for item in args.input]
    mapping = build_mapping(inputs)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path_map = {
        "C:\\Users\\goe\\AppData\\Local\\Temp\\kilo\\core_ai_5": "<eval>",
        "C:\\Users\\goe\\AppData\\Local\\Temp\\kilo\\core_ai_4": "<eval>",
        "C:\\Users\\goe\\AppData\\Local\\Temp\\kilo\\core_ai_1": "<eval>",
        "C:\\Users\\goe\\core_ai_3_eval": "<models>",
        "C:\\Users\\goe\\wp3_vlm_benchmark": "<runtime>",
        "C:\\Users\\goe\\Build\\Formatting\\Yfirferð teikninga númera sniða": "<repo>",
    }
    manifest = {
        "drawing_aliases": mapping,
        "files": [],
    }
    for path in inputs:
        payload = json.loads(path.read_text(encoding="utf-8"))
        sanitized = sanitize_value(payload, mapping, path_map)
        target = out_dir / path.name
        target.write_text(json.dumps(sanitized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest["files"].append({"raw_name": path.name, "sanitized_name": target.name})
    (out_dir / "sanitization_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"aliases": len(mapping), "files": len(inputs), "out": str(out_dir)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
