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
    # Stage 1 offline OCR foundation. OFF by default; no default V1/V2 code
    # path reads it. Enabling it only permits the isolated OCR qualification
    # tool to run unless the Stage 3 fusion flag below is also enabled.
    ocr_experimental_enabled: bool = False
    # Stage 3 experimental native/OCR fusion. Requires the master flag above.
    # OFF by default; installed releases and normal V1/V2 runs are unchanged.
    ocr_fusion_enabled: bool = False
    # Bounded OCR resources. One engine instance is reused per indexing run.
    ocr_num_threads: int = 4
    ocr_inter_op_threads: int = 1
    ocr_max_regions: int = 32
    ocr_max_tiles: int = 64
    ocr_region_dpi: int = 200
    ocr_max_image_pixels: int = 16_000_000
    # Total rendered pixels across one page's OCR plan. This bounds aggregate
    # CPU/memory even when many individually valid regions are planned.
    ocr_page_pixel_budget: int = 128_000_000
    # Wall-clock ceiling for one page's OCR pass. The dominant measured cost on
    # large raster sheets is ONNX inference, not rendering or model startup; a
    # pathological page must therefore be bounded at a safe region boundary
    # rather than left unbounded. On expiry the remaining planned regions stay
    # pending and the page is reported as partially analyzed (never complete).
    # 0 disables the ceiling. The default leaves headroom over the measured
    # 90-200 s normal cost of an A1 raster page on this hardware.
    ocr_page_time_budget_s: float = 300.0
    # CONSTRUCTION REVIEW-29: hard per-inference wall-clock boundary. The OCR
    # engine runs in a persistent child process so a single pathological native
    # ONNX inference can be terminated without killing the review/database
    # process. The page budget above remains the outer bound; this closes the
    # one native call that the page budget could not interrupt.
    ocr_inference_isolation_enabled: bool = True
    ocr_inference_timeout_s: float = 90.0
    ocr_inference_startup_timeout_s: float = 120.0
    # A bounded restart policy prevents a permanently broken inference from
    # causing an unlimited worker restart loop. A timeout withholds the region
    # and makes the page partial; later regions on the page/run may still run
    # until these caps are reached.
    ocr_inference_max_timeouts_per_page: int = 2
    ocr_inference_max_timeouts_per_run: int = 4
    ocr_min_confidence: float = 0.0
    # Offline Core 1: conservative admission of OCR observations into the
    # existing dimension-annotation evidence layer. This does not admit an OCR
    # value as a confirmed dimension; a value still needs independent native
    # vector geometry and scale agreement to become geometry-corroborated.
    ocr_engineering_min_confidence: float = 0.80
    ocr_engineering_max_spans: int = 80
    # Offline Core 1R: run the existing deterministic V1 type-level comparison
    # when OCR qualification mode is active, and admit only *geometry-
    # corroborated* OCR-assisted tagged chains into it. OFF by default; the
    # explicit ``--offline-ocr`` source switch enables it. It does not enable
    # OCR in a frozen/installed build (``ocr_feature`` still fails closed).
    ocr_engineering_comparison_enabled: bool = False
    # CONSTRUCTION REVIEW-27: bounded advisory raster dimension-apparatus
    # detection. It runs only inside an OCR-required page, only records
    # evidence on OCR-only annotations, and never makes an annotation
    # comparison-eligible or changes native vector detection. Enabled by the
    # offline full-review profile; OFF for every native-only run.
    raster_apparatus_enabled: bool = False
    raster_apparatus_dpi: int = 200
    raster_apparatus_max_candidates: int = 12
    raster_apparatus_max_roi_pixels: int = 6_000_000
    # Optional explicit model directory for isolated tests/qualification.
    # ``ocr_model_dir_requested`` preserves the caller's exact path so the
    # frozen-build authority check can reject relative, traversal and
    # link/junction aliases before ``ocr_model_dir`` is resolved for the loader.
    # A qualified frozen build ignores this override and uses only its bundled
    # approved directory (see ``ocr_feature.resolve_ocr_model_dir``).
    ocr_model_dir: Path | None = None
    ocr_model_dir_requested: Path | None = None
    # Verified source-snapshot retention. Snapshots live under the app-owned
    # data directory and are removed when the runtime closes. Crash leftovers
    # are reclaimed at the next OCR runtime start using an ownership marker and
    # conservative liveness checks. These limits never apply to user drawings.
    ocr_snapshot_max_bytes: int = 2 * 1024 * 1024 * 1024
    ocr_snapshot_min_free_bytes: int = 256 * 1024 * 1024
    ocr_snapshot_stale_seconds: int = 24 * 60 * 60
    ocr_snapshot_cleanup_enabled: bool = True
    # Stage 4B-2 experimental V1 integration. When enabled, ordinary V1
    # detection may reuse the existing deterministic type-level dimension
    # comparison over already-indexed native tagged chains and persisted
    # shared-element relationships. OFF by default and deliberately not wired
    # to the bridge/installed analysis surface: no installed user starts a new
    # comparison workload until a later authorized activation stage.
    native_dimension_comparison_enabled: bool = False
    # WP4A: controlled local VLM assistance. OFF by default; no installed build
    # ships model weights yet. When enabled it runs the *existing* visual
    # provider interface against a loopback llama.cpp runtime and records only
    # advisory, unverified visual candidates. It never admits a comparison or a
    # finding and never contacts a cloud provider.
    local_vlm_enabled: bool = False
    local_vlm_manifest: Path | None = None
    local_vlm_model_dir: Path | None = None
    local_vlm_max_tasks: int = 20
    local_vlm_per_page: int = 1
    local_vlm_timeout_s: float = 180.0
    local_vlm_load_timeout_s: float = 180.0
    local_vlm_ctx: int = 8192
    local_vlm_threads: int = 8
    local_vlm_gpu_layers: int = 0
    local_vlm_image_max_tokens: int = 1024
    local_vlm_max_output_tokens: int = 512

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir).resolve()
        if self.db_path is None:
            self.db_path = self.data_dir / DEFAULT_DB_FILENAME
        else:
            self.db_path = Path(self.db_path).resolve()
        if self.source_root is not None:
            self.source_root = Path(self.source_root).resolve()
        if self.ocr_model_dir is not None:
            requested = Path(self.ocr_model_dir).expanduser()
            if self.ocr_model_dir_requested is None:
                self.ocr_model_dir_requested = requested
            self.ocr_model_dir = requested.resolve()
        if self.local_vlm_manifest is not None:
            self.local_vlm_manifest = Path(self.local_vlm_manifest).expanduser().resolve()
        if self.local_vlm_model_dir is not None:
            self.local_vlm_model_dir = Path(self.local_vlm_model_dir).expanduser().resolve()
        if self.ocr_inference_isolation_enabled:
            if not (float(self.ocr_inference_timeout_s) > 0):
                raise ValueError(
                    "ocr_inference_timeout_s must be positive when OCR inference "
                    "isolation is enabled"
                )
            if not (float(self.ocr_inference_startup_timeout_s) > 0):
                raise ValueError(
                    "ocr_inference_startup_timeout_s must be positive when OCR "
                    "inference isolation is enabled"
                )
            if int(self.ocr_inference_max_timeouts_per_page) < 1:
                raise ValueError(
                    "ocr_inference_max_timeouts_per_page must be >= 1 when OCR "
                    "inference isolation is enabled"
                )
            if int(self.ocr_inference_max_timeouts_per_run) < 1:
                raise ValueError(
                    "ocr_inference_max_timeouts_per_run must be >= 1 when OCR "
                    "inference isolation is enabled"
                )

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
