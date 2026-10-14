"""Runtime configuration for the BIM drawing ingestion engine."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .constants import ENGINE_VERSION, VISUAL_DIR_NAME

DEFAULT_DB_FILENAME = "bim_review.sqlite3"
DEFAULT_REPORTS_SUBDIR = "reports"

# The engine lives in <repo>/bim_review_engine/. Generated artifacts default to
# <engine>/data/ so they never touch the source drawings or protected files.
ENGINE_DIR = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    """Resolved configuration for a single engine invocation."""

    data_dir: Path
    source_root: Path | None = None
    db_path: Path | None = None
    min_native_text_chars: int = 20
    engine_version: str = ENGINE_VERSION
    profile: str = "auto"

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir).resolve()
        if self.db_path is None:
            self.db_path = self.data_dir / DEFAULT_DB_FILENAME
        else:
            self.db_path = Path(self.db_path).resolve()
        if self.source_root is not None:
            self.source_root = Path(self.source_root).resolve()

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / DEFAULT_REPORTS_SUBDIR

    @property
    def visual_dir(self) -> Path:
        """Controlled local storage for rendered images and visual caches."""
        return self.data_dir / VISUAL_DIR_NAME

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.visual_dir.mkdir(parents=True, exist_ok=True)


def default_data_dir() -> Path:
    """Default artifact directory, overridable via BIM_DATA_DIR env var."""
    override = os.environ.get("BIM_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return ENGINE_DIR / "data"
