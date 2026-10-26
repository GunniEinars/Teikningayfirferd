"""Source discovery: recursively find PDF drawings and register their identity.

Every source file is identified by the SHA-256 of its *bytes*. Discovery never
silently omits a file: if a file cannot be read or hashed, it is still returned
with an ``error`` so the caller can record an explicit failure.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

_HASH_CHUNK = 1024 * 1024


@dataclass
class DiscoveredFile:
    rel_path: str
    abs_path: str
    size_bytes: int | None = None
    mtime: float | None = None
    sha256: str | None = None
    error: str | None = None

    @property
    def readable(self) -> bool:
        return self.sha256 is not None and self.error is None


@dataclass
class DiscoveryResult:
    source_root: str
    files: list[DiscoveredFile] = field(default_factory=list)
    non_pdf_count: int = 0
    #: Every non-PDF entry under the selected root (path + stat only). They are
    #: deliberately not hashed: they are unsupported inputs, not drawing
    #: content. Core 2 records one explicit unsupported disposition per entry.
    unsupported: list[DiscoveredFile] = field(default_factory=list)

    @property
    def pdf_count(self) -> int:
        return len(self.files)

    @property
    def readable_count(self) -> int:
        return sum(1 for f in self.files if f.readable)

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.files if not f.readable)


def sha256_file(path: str | os.PathLike[str]) -> str:
    """Stream a file and return its SHA-256 hex digest."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(_HASH_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def to_rel_path(source_root: Path, path: Path) -> str:
    """Stable, forward-slash relative path (independent of OS separator)."""
    return Path(os.path.relpath(path, source_root)).as_posix()


def _walk_source(source_root: Path) -> tuple[list[Path], list[Path]]:
    """Recursively list PDFs and non-PDF files.

    Symlinked directories are not followed, to avoid traversal loops. Both lists
    are sorted deterministically by lower-case relative path.
    """
    pdfs: list[Path] = []
    other: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(source_root, followlinks=False):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            if name.lower().endswith(".pdf"):
                pdfs.append(full)
            else:
                other.append(full)
    pdfs.sort(key=lambda p: to_rel_path(source_root, p).lower())
    other.sort(key=lambda p: to_rel_path(source_root, p).lower())
    return pdfs, other


def iter_pdf_paths(source_root: Path) -> tuple[list[Path], int]:
    """Recursively list PDFs (case-insensitive) plus a count of other files."""

    pdfs, other = _walk_source(source_root)
    return pdfs, len(other)


def discover(source_root: str | os.PathLike[str], hash_files: bool = True) -> DiscoveryResult:
    """Discover all PDFs under ``source_root`` and optionally hash them.

    Non-PDF files are returned in ``result.unsupported`` with stat metadata only;
    they are never hashed or treated as drawings. This keeps the existing
    ``files``/``manifest_map`` content contract unchanged while allowing Core 2
    to record an explicit unsupported disposition for every selected entry.
    """
    root = Path(source_root).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Source directory does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Source path is not a directory: {root}")

    paths, other = _walk_source(root)
    result = DiscoveryResult(source_root=str(root), non_pdf_count=len(other))
    for path in paths:
        rel = to_rel_path(root, path)
        entry = DiscoveredFile(rel_path=rel, abs_path=str(path))
        try:
            st = path.stat()
            entry.size_bytes = st.st_size
            entry.mtime = st.st_mtime
        except OSError as exc:  # pragma: no cover - platform dependent
            entry.error = f"stat failed: {exc.__class__.__name__}: {exc}"
            result.files.append(entry)
            continue
        if hash_files:
            try:
                entry.sha256 = sha256_file(path)
            except OSError as exc:
                entry.error = f"hash failed: {exc.__class__.__name__}: {exc}"
        result.files.append(entry)
    for path in other:
        rel = to_rel_path(root, path)
        entry = DiscoveredFile(rel_path=rel, abs_path=str(path))
        try:
            st = path.stat()
            entry.size_bytes = st.st_size
            entry.mtime = st.st_mtime
        except OSError as exc:  # pragma: no cover - platform dependent
            entry.error = f"stat failed: {exc.__class__.__name__}: {exc}"
        result.unsupported.append(entry)
    return result


def manifest_map(files: list[DiscoveredFile]) -> dict[str, str | None]:
    """Map rel_path -> sha256 (None for unreadable entries)."""
    return {f.rel_path: f.sha256 for f in files}


@dataclass
class ManifestDiff:
    added: list[str]
    removed: list[str]
    changed: list[str]

    @property
    def identical(self) -> bool:
        return not (self.added or self.removed or self.changed)

    def describe(self) -> str:
        parts = []
        if self.added:
            parts.append(f"added={len(self.added)}: {self.added[:5]}")
        if self.removed:
            parts.append(f"removed={len(self.removed)}: {self.removed[:5]}")
        if self.changed:
            parts.append(f"changed={len(self.changed)}: {self.changed[:5]}")
        return "; ".join(parts) if parts else "identical"


def diff_manifest(
    stored: dict[str, str | None], current: dict[str, str | None]
) -> ManifestDiff:
    """Compare a stored manifest (run_files) against a fresh scan."""
    stored_keys = set(stored)
    current_keys = set(current)
    added = sorted(current_keys - stored_keys)
    removed = sorted(stored_keys - current_keys)
    changed = sorted(
        k for k in (stored_keys & current_keys) if stored[k] != current[k]
    )
    return ManifestDiff(added=added, removed=removed, changed=changed)
