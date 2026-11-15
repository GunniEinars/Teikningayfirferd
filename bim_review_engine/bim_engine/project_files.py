"""Phase 4E.4 §5 — safe local project-file resolution for the review viewer.

The future Tauri Drawing Review workspace must open the source PDF that a
finding's evidence points at. That must never be a path supplied by a model or
by free text: it must be a **registered** project-relative path whose bytes still
match the identity recorded when the collection was ingested.

This module implements, read-only, the resolution contract:

* locate a PDF inside its registered project folder (the run's authorized
  ``source_root``);
* verify the file still matches the stored content hash (and size);
* resolve a moved file by user-directed relinking, but only when the candidate
  is inside an authorized project root and its bytes match the stored identity;
* reject missing, changed or mismatched files instead of guessing;
* refuse any path that escapes an authorized project root (``..``, absolute
  paths, drive letters, UNC paths, symlink/junction escapes).

It performs no network call and never opens a path that was not first validated
against the stored identity. It does not modify the drawings or the database
except for an optional audit event on an explicit relink.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from .storage import Database

RESOLVER_VERSION = "1.0.0"

# Statuses of a resolution attempt.
STATUS_RESOLVED = "resolved"     # registered path exists and matches identity
STATUS_RELINKED = "relinked"     # a user-chosen path matched the stored identity
STATUS_MISSING = "missing"       # registered path does not exist
STATUS_MISMATCH = "mismatch"     # a file exists but its bytes differ
STATUS_REJECTED = "rejected"     # path escaping / not authorized / not registered


class ProjectFileError(Exception):
    """Base class for a refused or failed project-file resolution."""


class UnauthorizedPathError(ProjectFileError):
    """The requested path escapes every authorized project root."""


class UnregisteredFileError(ProjectFileError):
    """The run has no registered file at the requested relative path."""


class FileUnavailableError(ProjectFileError):
    """The registered (or candidate) file does not exist / is not readable."""


class IdentityMismatchError(ProjectFileError):
    """The file exists but its content does not match the stored identity."""


@dataclass(frozen=True)
class ResolvedFile:
    """The outcome of resolving (or refusing) one project file."""

    status: str
    rel_path: str
    abs_path: str | None
    sha256: str | None
    expected_sha256: str | None
    project_root: str | None
    size_bytes: int | None = None
    detail: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (STATUS_RESOLVED, STATUS_RELINKED)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "rel_path": self.rel_path,
            "abs_path": self.abs_path,
            "sha256": self.sha256,
            "expected_sha256": self.expected_sha256,
            "project_root": self.project_root,
            "size_bytes": self.size_bytes,
            "detail": self.detail,
            "ok": self.ok,
            **({"extra": self.extra} if self.extra else {}),
        }


def _sha256_file(path: Path, *, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _reject_absolute_or_traversal(rel_path: str) -> str:
    """Validate a caller-supplied *relative* path before touching the filesystem.

    Raises :class:`UnauthorizedPathError` for an absolute path, a drive letter, a
    UNC path, or a path containing a ``..`` segment. The caller-supplied string is
    treated as untrusted input (e.g. it may have come from a report or a model).
    """
    if rel_path is None or str(rel_path).strip() == "":
        raise UnauthorizedPathError("empty relative path")
    raw = str(rel_path)
    if "\x00" in raw:
        raise UnauthorizedPathError("nul byte in path")
    # Normalise separators for the traversal check, then reject dangerous forms.
    unified = raw.replace("\\", "/")
    if unified.startswith("/") or unified.startswith("//"):
        raise UnauthorizedPathError(f"absolute path not allowed: {rel_path!r}")
    if Path(raw).is_absolute() or (len(raw) >= 2 and raw[1] == ":"):
        raise UnauthorizedPathError(f"absolute/drive path not allowed: {rel_path!r}")
    parts = [p for p in unified.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise UnauthorizedPathError(f"path traversal not allowed: {rel_path!r}")
    # EV-14F: a drive-relative component ("sub/C:plan.pdf") is unsafe. Path()
    # would drop the preceding segment and return "C:plan.pdf", which resolves
    # against the current directory of drive C instead of the project root.
    if any(len(part) >= 2 and part[1] == ":" for part in parts):
        raise UnauthorizedPathError(f"drive-relative path not allowed: {rel_path!r}")
    return str(Path(*parts)) if parts else raw


def normalize_relative(rel_path: str) -> str:
    """Public, side-effect-free relative-path validator/normalizer."""
    return _reject_absolute_or_traversal(rel_path)


def _within(root: Path, candidate: Path) -> bool:
    try:
        return candidate == root or candidate.is_relative_to(root)
    except ValueError:  # pragma: no cover - defensive on odd path types
        return False


def authorized_root(project_root: str | os.PathLike) -> Path:
    """Normalize a registered project root to an absolute, resolved path.

    Does **not** require the root to exist: a collection that is offline or has
    moved is reported downstream as ``missing`` (prompting a relink) rather than
    raising. Every containment check in this module resolves through here, so
    path comparison is always on resolved semantics, never string prefixes.
    """
    return Path(project_root).resolve()


def resolve_in_project(project_root: str | os.PathLike, rel_path: str) -> Path:
    """Resolve ``rel_path`` under ``project_root`` or refuse.

    Symlink/junction escapes are caught by comparing the *resolved* candidate
    against the *resolved* root, so a link inside the folder that points outside
    it is rejected.
    """
    root = authorized_root(project_root)
    safe_rel = _reject_absolute_or_traversal(rel_path)
    candidate = (root / safe_rel).resolve()
    if not _within(root, candidate):
        raise UnauthorizedPathError(
            f"resolved path escapes authorized root: {candidate} not under {root}"
        )
    return candidate


def verify_identity(
    path: Path, expected_sha256: str | None, *, expected_size: int | None = None
) -> str:
    """Hash ``path`` and confirm it matches the stored identity.

    Returns the observed hash. Raises :class:`FileUnavailableError` when the file
    is missing and :class:`IdentityMismatchError` when the bytes differ.
    """
    if not path.exists() or not path.is_file():
        raise FileUnavailableError(f"file does not exist: {path}")
    if expected_size is not None:
        try:
            if path.stat().st_size != int(expected_size):
                # A size mismatch is a definitive content mismatch; still hash to
                # report the observed digest, then fail closed.
                observed = _sha256_file(path)
                raise IdentityMismatchError(
                    f"size mismatch for {path}: expected {expected_size}, "
                    f"observed {path.stat().st_size} ({observed})"
                )
        except OSError as exc:  # pragma: no cover - race
            raise FileUnavailableError(f"cannot stat {path}: {exc}") from exc
    observed = _sha256_file(path)
    if expected_sha256 and observed != expected_sha256:
        raise IdentityMismatchError(
            f"content mismatch for {path}: expected {expected_sha256}, observed {observed}"
        )
    return observed


def _registered_row(db: Database, run_id: str, rel_path: str):
    # Discovery registers forward-slash relative paths; normalize_relative() returns
    # the OS-native form (backslashes on Windows). Look up the registered form so a
    # file in a subfolder resolves on every platform.
    row = db.get_run_file_by_path(run_id, rel_path)
    if row is None:
        posix = str(rel_path).replace("\\", "/")
        if posix != rel_path:
            row = db.get_run_file_by_path(run_id, posix)
    return row


def resolve_source(
    db: Database,
    run_id: str,
    rel_path: str,
    *,
    project_root: str | os.PathLike | None = None,
) -> ResolvedFile:
    """Resolve a registered run file to a verified local path.

    The relative path must be **registered** for the run; an unregistered path is
    refused even if it exists on disk. ``project_root`` defaults to the run's
    recorded ``source_root`` (the authorized root).
    """
    run = db.get_run(run_id)
    if run is None:
        raise ProjectFileError(f"run not found: {run_id}")
    try:
        safe_rel = normalize_relative(rel_path)
    except UnauthorizedPathError as exc:
        return ResolvedFile(STATUS_REJECTED, str(rel_path), None, None, None, None,
                            detail=str(exc))
    row = _registered_row(db, run_id, safe_rel)
    if row is None:
        raise UnregisteredFileError(f"{safe_rel!r} is not a registered file of run {run_id}")
    expected_sha = row["sha256"]
    expected_size = row["size_bytes"]
    root = authorized_root(project_root) if project_root else authorized_root(run["source_root"])
    try:
        candidate = resolve_in_project(root, safe_rel)
    except UnauthorizedPathError as exc:
        return ResolvedFile(STATUS_REJECTED, safe_rel, None, None, expected_sha, str(root),
                            detail=str(exc))
    if not candidate.exists():
        return ResolvedFile(STATUS_MISSING, safe_rel, str(candidate), None, expected_sha,
                            str(root), size_bytes=expected_size,
                            detail="registered file not found at its recorded location; "
                                   "user-directed relinking may resolve it")
    try:
        observed = verify_identity(candidate, expected_sha, expected_size=expected_size)
    except IdentityMismatchError as exc:
        return ResolvedFile(STATUS_MISMATCH, safe_rel, str(candidate), None, expected_sha,
                            str(root), detail=str(exc))
    except FileUnavailableError as exc:
        return ResolvedFile(STATUS_MISSING, safe_rel, None, None, expected_sha, str(root),
                            detail=str(exc))
    return ResolvedFile(STATUS_RESOLVED, safe_rel, str(candidate), observed, expected_sha,
                        str(root), size_bytes=expected_size,
                        detail="registered path matches stored identity")


def relink_source(
    db: Database,
    run_id: str,
    rel_path: str,
    candidate_path: str | os.PathLike,
    *,
    project_root: str | os.PathLike | None = None,
    record_event: bool = True,
) -> ResolvedFile:
    """User-directed relinking of a moved source file.

    The candidate must live inside an authorized project root **and** its bytes
    must match the identity stored for ``rel_path``. Anything else is refused. A
    verified relink is returned as ``status="relinked"``; an optional audit event
    is recorded (the drawings and findings are never modified).
    """
    run = db.get_run(run_id)
    if run is None:
        raise ProjectFileError(f"run not found: {run_id}")
    safe_rel = normalize_relative(rel_path)
    row = _registered_row(db, run_id, safe_rel)
    if row is None:
        raise UnregisteredFileError(f"{safe_rel!r} is not a registered file of run {run_id}")
    expected_sha = row["sha256"]
    expected_size = row["size_bytes"]
    root = authorized_root(project_root) if project_root else authorized_root(run["source_root"])

    candidate = Path(candidate_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if not _within(root, candidate):
        return ResolvedFile(STATUS_REJECTED, safe_rel, str(candidate), None, expected_sha,
                            str(root),
                            detail=f"relink target is outside the authorized project root {root}")
    if not candidate.exists() or not candidate.is_file():
        return ResolvedFile(STATUS_MISSING, safe_rel, str(candidate), None, expected_sha,
                            str(root), detail="relink target does not exist")
    try:
        observed = verify_identity(candidate, expected_sha, expected_size=expected_size)
    except IdentityMismatchError as exc:
        return ResolvedFile(STATUS_MISMATCH, safe_rel, str(candidate), None, expected_sha,
                            str(root), detail=str(exc))
    resolved = ResolvedFile(
        STATUS_RELINKED, safe_rel, str(candidate), observed, expected_sha, str(root),
        size_bytes=expected_size,
        detail="relinked path matches the stored identity",
    )
    if record_event:
        db.add_event(
            run_id, "source_relinked",
            f"{safe_rel} -> {candidate} (sha256 match)",
        )
    return resolved


def scan_for_identity(
    root: str | os.PathLike,
    sha256: str,
    *,
    max_files: int = 5000,
    exts: tuple[str, ...] = (".pdf",),
) -> str | None:
    """Search an **authorized** root for a file whose content matches ``sha256``.

    Deterministic (sorted walk) and bounded. Returns the absolute path of the
    first match, or ``None``. Used to offer relink candidates without trusting a
    caller-supplied path.
    """
    base = authorized_root(root)
    if not base.exists():
        return None
    checked = 0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames.sort()
        for name in sorted(filenames):
            if exts and not name.lower().endswith(exts):
                continue
            candidate = Path(dirpath) / name
            checked += 1
            if checked > max_files:
                return None
            try:
                if _sha256_file(candidate) == sha256:
                    return str(candidate)
            except OSError:
                continue
    return None


__all__ = [
    "RESOLVER_VERSION",
    "STATUS_RESOLVED",
    "STATUS_RELINKED",
    "STATUS_MISSING",
    "STATUS_MISMATCH",
    "STATUS_REJECTED",
    "ProjectFileError",
    "UnauthorizedPathError",
    "UnregisteredFileError",
    "FileUnavailableError",
    "IdentityMismatchError",
    "ResolvedFile",
    "normalize_relative",
    "authorized_root",
    "resolve_in_project",
    "verify_identity",
    "resolve_source",
    "relink_source",
    "scan_for_identity",
]
