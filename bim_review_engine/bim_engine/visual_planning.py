"""Phase 4 adaptive task planning, resource estimation and budget control.

Planning is fully deterministic and offline: it reads the persisted Phase 1-3
evidence and produces a prioritised list of work units (pages, regions, tiles,
candidate verifications, cross-drawing comparisons). A dry run prints the plan
and its estimated cost before any paid call is made.

Sizing is adaptive, not a fixed page count: a page is split into tiles only when
a single render would exceed the configured pixel budget, and candidate
verification/cross-drawing tasks are sized from the relationship graph rather
than from the number of drawings.
"""

from __future__ import annotations

import json as _json
from collections import Counter
from dataclasses import dataclass, field

from .constants import (
    COVERAGE_FAILED,
    COVERAGE_INCOMPLETE,
    COVERAGE_NOT_COVERED,
    COVERAGE_PARTIAL,
    DEFAULT_LABEL_HEIGHT_PT,
    EDGE_DRAWING_REFERENCES,
    EDGE_DRAWING_MENTIONS,
    MIN_EFFECTIVE_LABEL_PX,
    OUTPUT_TOKENS_BY_TASK,
    REGION_REQUIRED,
    VALID_INCOMPLETE,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_UNVERIFIED_REF,
    VTASK_CANDIDATE_VERIFY,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
    VTASK_PAGE_OVERVIEW,
    VTASK_REGION_DISCOVERY,
    VTASK_TILE,
)
from .index_store import IndexStore, stable_hash
from .storage import Database
from .visual_store import page_file_index

# ---------------------------------------------------------------------------
# Adaptive follow-up eligibility policy.
#
# DEMO21 amplification remediation. A *paid* higher-resolution follow-up crop is
# only justified when the target is concretely unresolved. An observation the
# deterministic validator already accepted (``validated`` /
# ``validated_coordinate_approximate``) must not be re-inspected merely because
# the model's own ``requires_further_inspection`` flag was set: on the 116-sheet
# DEMO21 run that alone produced a 2.4x follow-up fan-out, 92% of it on reads the
# validator had already accepted.
#
# The policy is versioned so a historical run (planned under an earlier policy)
# is never silently re-interpreted: the version is recorded on every enqueued
# follow-up and on every reconciliation event/plan.
#
# These live in the planner module (not ``constants.py``) so the frozen Phase 5H
# constants artifact is not disturbed by a planner-policy change.
# ---------------------------------------------------------------------------
FOLLOWUP_POLICY_VERSION = 2

# Observation validation statuses that represent a *concrete* unresolved
# uncertainty: the deterministic validator could not support the read, so a
# higher-resolution crop can genuinely add evidence. Absence from this tuple
# means "already sufficiently supported — do not schedule a paid re-crop".
FOLLOWUP_NEEDS_INSPECTION_STATUSES = (
    VALID_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_UNVERIFIED_REF,
    VALID_INCOMPLETE,
)

# Follow-up reasons, in deterministic priority order (lower number = scheduled
# first). ``failed_task`` and validator-confirmed low-trust reads are the
# strongest concrete signals; model-requested regions and page-level coverage
# gaps are weaker and are the first to be dropped by the per-page cap.
FOLLOWUP_PRIORITY = {
    "failed_task": 12,
    "requires_inspection": 13,
    "comparison_missing_observation": 14,
    "model_requested_region": 15,
    "incomplete_coverage": 18,
}

# The most follow-up crops a single drawing may contribute in one round. A dense
# sheet full of marker numbers must not request hundreds of paid crops (DEMO21:
# up to 354 on one sheet, mean 44.7). This is a measurable coverage bound applied
# after deterministic prioritisation, not cheapest-first truncation.
DEFAULT_FOLLOWUP_PER_PAGE_CAP = 25

# -- estimation heuristics (clearly labelled as estimates) ------------------
PROMPT_OVERHEAD_TOKENS = 900
CONTEXT_TOKENS_PER_PAGE = 350
OUTPUT_TOKENS_PER_KIND = {
    VTASK_PAGE_OVERVIEW: OUTPUT_TOKENS_BY_TASK.get(VTASK_PAGE_OVERVIEW, 8192),
    VTASK_REGION_DISCOVERY: OUTPUT_TOKENS_BY_TASK.get(VTASK_REGION_DISCOVERY, 8192),
    VTASK_TILE: OUTPUT_TOKENS_BY_TASK.get(VTASK_TILE, 8192),
    VTASK_CANDIDATE_VERIFY: OUTPUT_TOKENS_BY_TASK.get(VTASK_CANDIDATE_VERIFY, 4096),
    VTASK_CROSS_COMPARE: OUTPUT_TOKENS_BY_TASK.get(VTASK_CROSS_COMPARE, 4096),
    VTASK_OBSERVATION_EXTRACT: OUTPUT_TOKENS_BY_TASK.get(VTASK_OBSERVATION_EXTRACT, 4096),
}
DEFAULT_PRICE_IN = 0.0
DEFAULT_PRICE_OUT = 0.0

# Below this effective dpi a whole-sheet overview stops being legible enough to
# be a useful discovery image; only then is a page split into tiles.
MIN_OVERVIEW_DPI = 100.0


@dataclass
class VisualBudget:
    max_tasks: int | None = None
    max_pages: int | None = None
    max_images: int | None = None
    max_input_tokens: int | None = None
    max_output_tokens: int | None = None
    max_cost: float | None = None
    currency: str | None = None
    max_retries: int = 2
    max_concurrency: int = 1

    def to_dict(self) -> dict:
        return {
            "max_tasks": self.max_tasks,
            "max_pages": self.max_pages,
            "max_images": self.max_images,
            "max_input_tokens": self.max_input_tokens,
            "max_output_tokens": self.max_output_tokens,
            "max_cost": self.max_cost,
            "currency": self.currency,
            "max_retries": self.max_retries,
            "max_concurrency": self.max_concurrency,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "VisualBudget":
        if not data:
            return cls()
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class PlannedTask:
    task_kind: str
    page_uid: str | None = None
    target_page_uid: str | None = None
    finding_id: int | None = None
    relationship_edge_id: int | None = None
    region: dict | None = None
    # Phase 4D.1: the target-side crop region for a cross-drawing comparison.
    target_region: dict | None = None
    context: dict = field(default_factory=dict)
    priority: int = 100
    dedupe_key: str = ""
    n_images: int = 1
    # Phase 8: the engineering skill (and exact version) a task belongs to. It is
    # persisted with the task and the observations it produces. ``None`` for the
    # pre-existing task kinds, so their dedupe keys are unchanged.
    skill_id: str | None = None
    skill_version: str | None = None

    def compute_dedupe_key(self) -> str:
        region = self.region or {}
        rect = region.get("pdf_rect") or []
        target_region = self.target_region or {}
        target_rect = target_region.get("pdf_rect") or []
        anchor = (region.get("anchor_x"), region.get("anchor_y"))
        target_anchor = (target_region.get("anchor_x"), target_region.get("anchor_y"))
        parts = [
            "vtask",
            self.task_kind,
            self.page_uid or "",
            self.target_page_uid or "",
            self.finding_id or 0,
            self.relationship_edge_id or 0,
            tuple(round(float(v)) for v in rect),
            tuple(round(float(v)) for v in target_rect),
            tuple(None if v is None else round(float(v)) for v in anchor),
            tuple(None if v is None else round(float(v)) for v in target_anchor),
        ]
        # A skill-bound task for the same page/edge/region must not collide with
        # the base task of the same kind; include the skill id only when set so
        # existing (skill-less) dedupe keys are byte-for-byte unchanged.
        if self.skill_id:
            parts.append(self.skill_id)
        self.dedupe_key = stable_hash(*parts)
        return self.dedupe_key


@dataclass
class PlanEstimate:
    tasks: int = 0
    pages: int = 0          # distinct pages touched by any task
    overviews: int = 0      # whole-sheet overview tasks
    regions: int = 0
    tiles: int = 0
    verifications: int = 0
    comparisons: int = 0
    extractions: int = 0
    images: int = 0
    est_input_tokens: int = 0
    est_output_tokens: int = 0
    est_cost: float | None = None
    currency: str | None = None
    per_task_kind: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "tasks": self.tasks,
            "pages": self.pages,
            "overviews": self.overviews,
            "regions": self.regions,
            "tiles": self.tiles,
            "verifications": self.verifications,
            "comparisons": self.comparisons,
            "extractions": self.extractions,
            "images": self.images,
            "est_input_tokens": self.est_input_tokens,
            "est_output_tokens": self.est_output_tokens,
            "est_cost": self.est_cost,
            "currency": self.currency,
            "per_task_kind": self.per_task_kind,
            "note": "Token/cost figures are estimates, not measured usage.",
        }


def estimate_image_tokens(img_width: int, img_height: int) -> int:
    """Rough vision-token estimate; provider-specific details are not assumed."""
    return int((img_width * img_height) / 750)


def _cost(
    input_tokens: int, output_tokens: int,
    price_in: float | None, price_out: float | None, currency: str | None,
) -> tuple[float | None, str | None]:
    if price_in is None and price_out is None:
        return None, None
    cost = (
        input_tokens / 1000.0 * (price_in or 0.0)
        + output_tokens / 1000.0 * (price_out or 0.0)
    )
    return round(cost, 6), currency


def estimate_plan(
    tasks: list[PlannedTask],
    *,
    dpi: float = 144.0,
    price_in: float | None = None,
    price_out: float | None = None,
    currency: str | None = None,
    max_image_tokens: int | None = None,
) -> PlanEstimate:
    est = PlanEstimate()
    per_kind: dict[str, int] = {}
    pages: set[str] = set()
    total_in = 0
    total_out = 0
    total_images = 0
    zoom = dpi / 72.0
    for t in tasks:
        per_kind[t.task_kind] = per_kind.get(t.task_kind, 0) + 1
        est.tasks += 1
        if t.page_uid:
            pages.add(t.page_uid)
        if t.task_kind == VTASK_PAGE_OVERVIEW:
            est.overviews += 1
        elif t.task_kind == VTASK_TILE:
            est.tiles += 1
        elif t.task_kind == VTASK_REGION_DISCOVERY:
            est.regions += 1
        elif t.task_kind == VTASK_CANDIDATE_VERIFY:
            est.verifications += 1
        elif t.task_kind == VTASK_CROSS_COMPARE:
            est.comparisons += 1
        elif t.task_kind == VTASK_OBSERVATION_EXTRACT:
            est.extractions += 1

        # image token estimate from a representative window
        rect = (t.region or {}).get("pdf_rect")
        if rect:
            w = max(1.0, float(rect[2]) - float(rect[0]))
            h = max(1.0, float(rect[3]) - float(rect[1]))
            iw, ih = int(w * zoom), int(h * zoom)
        else:
            iw, ih = int(2384 * zoom), int(1684 * zoom)  # A1 approximation
        per_image = estimate_image_tokens(iw, ih)
        if max_image_tokens is not None:
            # A provider may cap tokens per image (e.g. DeepSeek: 1024). Clamp so
            # a paid-run estimate is grounded in the provider's real behaviour.
            per_image = min(per_image, int(max_image_tokens))
        n_img = max(1, int(t.n_images))
        total_images += n_img
        total_in += PROMPT_OVERHEAD_TOKENS + CONTEXT_TOKENS_PER_PAGE + n_img * per_image
        total_out += OUTPUT_TOKENS_PER_KIND.get(t.task_kind, 800)
    est.images = total_images
    est.est_input_tokens = total_in
    est.est_output_tokens = total_out
    cost, cur = _cost(total_in, total_out, price_in, price_out, currency)
    est.est_cost = cost
    est.currency = cur
    est.per_task_kind = per_kind
    est.pages = len(pages)
    return est


def budget_has_limits(budget: VisualBudget) -> bool:
    """True when the budget constrains task/image/token/cost spend at all."""
    return any(
        getattr(budget, field) is not None
        for field in (
            "max_tasks", "max_pages", "max_images",
            "max_input_tokens", "max_output_tokens", "max_cost",
        )
    )


def budget_exceeded(estimate: PlanEstimate, spent: dict, budget: VisualBudget) -> list[str]:
    """Return the list of budgets the estimate would exceed (empty = OK)."""
    reasons: list[str] = []
    tasks = estimate.tasks + int(spent.get("tasks", 0))
    images = estimate.images + int(spent.get("images", 0))
    in_tok = estimate.est_input_tokens + int(spent.get("input_tokens", 0))
    out_tok = estimate.est_output_tokens + int(spent.get("output_tokens", 0))
    cost = (estimate.est_cost or 0.0) + float(spent.get("cost", 0.0))
    if budget.max_tasks is not None and tasks > budget.max_tasks:
        reasons.append(f"tasks {tasks} > max_tasks {budget.max_tasks}")
    if budget.max_images is not None and images > budget.max_images:
        reasons.append(f"images {images} > max_images {budget.max_images}")
    if budget.max_input_tokens is not None and in_tok > budget.max_input_tokens:
        reasons.append(f"input tokens {in_tok} > max_input_tokens {budget.max_input_tokens}")
    if budget.max_output_tokens is not None and out_tok > budget.max_output_tokens:
        reasons.append(f"output tokens {out_tok} > max_output_tokens {budget.max_output_tokens}")
    if budget.max_cost is not None:
        if estimate.est_cost is None and spent.get("cost"):
            pass
        elif cost > budget.max_cost:
            reasons.append(f"cost {cost} > max_cost {budget.max_cost}")
    return reasons


# ---------------------------------------------------------------------------
# Plan construction from persisted evidence
# ---------------------------------------------------------------------------


class VisualPlanner:
    def __init__(self, db: Database):
        self.db = db
        self.store = IndexStore(db)

    def _page_meta(self, run_id: str) -> dict[str, dict]:
        return page_file_index(
            self.db, run_id,
            columns=("rp.page_uid", "rp.page_index", "rf.rel_path", "rf.sha256",
                     "p.width_pt", "p.height_pt", "p.crop_x0", "p.crop_y0",
                     "p.crop_x1", "p.crop_y1", "p.rotation"),
            order_by="rf.rel_path, rp.page_index",
        )

    def _identities(self, run_id: str) -> dict[str, dict]:
        # EV-15B-8J: the guard's effective view; a rejected sheet number never
        # labels a planned visual task.
        return {
            i["page_uid"]: dict(i)
            for i in self.store.iter_effective_identities(run_id)
        }

    def plan_discovery(
        self,
        run_id: str,
        *,
        limit_pages: int | None = None,
        max_pixels: int = 8_000_000,
        dpi: float = 144.0,
        page_uids: list[str] | None = None,
        adaptive: bool = True,
    ) -> list[PlannedTask]:
        from .visual_rendering import plan_render_regions

        page_meta = self._page_meta(run_id)
        identities = self._identities(run_id)
        label_heights = self._page_label_heights(run_id)
        uids = page_uids or list(page_meta.keys())
        tasks: list[PlannedTask] = []
        for puid in uids:
            meta = page_meta.get(puid)
            if meta is None:
                continue
            frame = (0.0, 0.0, float(meta["width_pt"] or 2384), float(meta["height_pt"] or 1684))
            label_pt = label_heights.get(puid, DEFAULT_LABEL_HEIGHT_PT)
            render_plan = plan_render_regions(
                frame,
                label_height_pt=label_pt,
                target_effective_px=MIN_EFFECTIVE_LABEL_PX,
                dpi=dpi,
                max_pixels=max_pixels,
            )
            ident = identities.get(puid, {})
            context = {
                "page_uid": puid,
                "drawing_identifier": ident.get("full_identifier"),
                "drawing_category": ident.get("drawing_category"),
                "scale": ident.get("scale"),
            }
            if not adaptive:
                tasks.extend(self._legacy_discovery_tasks(puid, frame, context, dpi, max_pixels))
                continue
            if not render_plan.needs_tiling:
                t = PlannedTask(
                    task_kind=VTASK_PAGE_OVERVIEW, page_uid=puid,
                    context={
                        **context, "render_role": "overview",
                        "coverage_complete": render_plan.complete,
                    },
                    priority=10, n_images=1,
                )
                t.compute_dedupe_key()
                tasks.append(t)
                continue
            # Overview for drawing context, plus adaptive overlapping tiles for
            # complete, legible coverage of the sheet.
            overview = PlannedTask(
                task_kind=VTASK_PAGE_OVERVIEW, page_uid=puid,
                context={
                    **context, "render_role": "overview",
                    "label_height_pt": label_pt,
                    "overview_effective_label_px": round(render_plan.overview_effective_label_px, 2),
                    "coverage_complete": render_plan.complete,
                },
                priority=10, n_images=1,
            )
            overview.compute_dedupe_key()
            tasks.append(overview)
            for tile in render_plan.tiles:
                t = PlannedTask(
                    task_kind=VTASK_TILE, page_uid=puid,
                    region={"pdf_rect": list(tile.rect)},
                    context={
                        **context, "render_role": "tile",
                        "label_height_pt": label_pt,
                        "effective_label_px": round(tile.effective_label_px, 2),
                        "coverage_complete": render_plan.complete,
                    },
                    priority=20, n_images=1,
                )
                t.compute_dedupe_key()
                tasks.append(t)
        if limit_pages is not None:
            allowed: set[str] = set()
            for t in tasks:
                if len(allowed) < limit_pages and t.page_uid:
                    allowed.add(t.page_uid)
            tasks = [t for t in tasks if t.page_uid in allowed]
        return tasks

    def _legacy_discovery_tasks(
        self, puid: str, frame, context: dict, dpi: float, max_pixels: int
    ) -> list[PlannedTask]:
        """Pre-4B.1 behaviour: one overview unless the overview dpi floor fails.

        Retained so an operator can explicitly disable adaptive tiling; the
        adaptive planner is the default path.
        """
        from .visual_rendering import adaptive_zoom, plan_tiles

        tasks: list[PlannedTask] = []
        overview_zoom = adaptive_zoom(frame[2] - frame[0], frame[3] - frame[1], dpi, max_pixels)
        tiles = (
            plan_tiles(frame, dpi=dpi, max_pixels=max_pixels)
            if overview_zoom * 72.0 < MIN_OVERVIEW_DPI
            else [frame]
        )
        # Always emit an overview so the coverage contract (overview_processed)
        # is satisfied on this path too; add tiles only when the sheet is split.
        t = PlannedTask(
            task_kind=VTASK_PAGE_OVERVIEW, page_uid=puid,
            context={**context, "render_role": "overview", "coverage_complete": True},
            priority=10, n_images=1,
        )
        t.compute_dedupe_key()
        tasks.append(t)
        if len(tiles) > 1:
            for rect in tiles:
                tile = PlannedTask(
                    task_kind=VTASK_TILE, page_uid=puid,
                    region={"pdf_rect": list(rect)},
                    context={**context, "render_role": "tile", "coverage_complete": True},
                    priority=20, n_images=1,
                )
                tile.compute_dedupe_key()
                tasks.append(tile)
        return tasks

    def _page_label_heights(self, run_id: str) -> dict[str, float]:
        """Smallest identifier-like label height (pt) measured per page.

        Falls back to the smallest text size on the page, then to the measured
        real-collection default. This is what makes tile sizing adapt to font
        size rather than a fixed page dimension.
        """
        from .visual_schema import looks_like_drawing_number

        out: dict[str, float] = {}
        rows = self.db.conn.execute(
            """
            SELECT rp.page_uid, ts.text, ts.size
            FROM run_pages rp
            JOIN text_spans ts ON ts.page_uid = rp.page_uid
            WHERE rp.run_id = ? AND ts.size IS NOT NULL AND ts.size > 0
            """,
            (run_id,),
        ).fetchall()
        id_min: dict[str, float] = {}
        all_min: dict[str, float] = {}
        for r in rows:
            puid = r["page_uid"]
            size = float(r["size"])
            if 1.0 <= size <= 96.0:
                if puid not in all_min or size < all_min[puid]:
                    all_min[puid] = size
                if looks_like_drawing_number(r["text"]):
                    if puid not in id_min or size < id_min[puid]:
                        id_min[puid] = size
        for puid in set(all_min) | set(id_min):
            out[puid] = id_min.get(puid, all_min.get(puid, DEFAULT_LABEL_HEIGHT_PT))
        return out

    def _followup_inspected_cells(
        self, visual_run_id: str
    ) -> tuple[set[tuple[str, int, int]], set[str]]:
        """Cells (and whole pages) a follow-up crop already targeted in a run.

        Anti-amplification: a ``region_discovery`` task is itself a
        higher-resolution inspection of its cell, so it must never seed another
        crop of the same cell. Without this bound the follow-up frontier
        re-schedules its own output and the same uncertainty recurses.
        """
        cells: set[tuple[str, int, int]] = set()
        pages: set[str] = set()
        for row in self.db.conn.execute(
            "SELECT page_uid, region_json FROM visual_tasks "
            "WHERE visual_run_id = ? AND task_kind = ?",
            (visual_run_id, VTASK_REGION_DISCOVERY),
        ):
            try:
                region = _json.loads(row["region_json"]) if row["region_json"] else {}
            except ValueError:
                region = {}
            if not isinstance(region, dict):
                region = {}
            ax, ay = region.get("anchor_x"), region.get("anchor_y")
            rect = region.get("pdf_rect")
            if ax is not None and ay is not None:
                cells.add((
                    row["page_uid"], int(round(float(ax) / 64.0)),
                    int(round(float(ay) / 64.0)),
                ))
            elif rect and len(rect) >= 4:
                cx = (float(rect[0]) + float(rect[2])) / 2.0
                cy = (float(rect[1]) + float(rect[3])) / 2.0
                cells.add((
                    row["page_uid"], int(round(cx / 64.0)), int(round(cy / 64.0)),
                ))
            else:
                pages.add(row["page_uid"])
        return cells, pages

    def plan_followup_inspection(
        self,
        run_id: str,
        visual_run_id: str,
        *,
        limit: int | None = None,
        context_pt: float = 320.0,
        per_page_cap: int | None = DEFAULT_FOLLOWUP_PER_PAGE_CAP,
        stats: dict | None = None,
    ) -> list[PlannedTask]:
        """Plan higher-resolution re-inspection for *concretely* unresolved areas.

        Eligibility policy v2 (DEMO21 amplification remediation). A paid crop is
        scheduled only for a target the analysis has a concrete reason to believe
        is unresolved:

        * a discovery tile/overview/region whose model call **failed**;
        * an observation the deterministic validator could **not support**
          (``FOLLOWUP_NEEDS_INSPECTION_STATUSES``). An observation the validator
          already accepted is *not* re-inspected merely because the model's own
          ``requires_further_inspection`` flag was set;
        * a **model-requested** higher-resolution region, when it was asked for by
          a first-pass task (a follow-up's own request is not re-scheduled);
        * a **comparison gap** (a needed side value was missing);
        * a page whose **coverage** is incomplete / unreadable.

        Two anti-amplification bounds, both deterministic, are applied:

        * a grid cell already targeted by a ``region_discovery`` task in this run
          is never re-scheduled — a follow-up cannot recursively spawn work on
          the same uncertainty;
        * at most ``per_page_cap`` crops per drawing per round, chosen by reason
          priority (``FOLLOWUP_PRIORITY``).

        Every selection and skip is counted when ``stats`` is supplied, so the
        decision is auditable without re-running the scan. ``stats["planned"]``
        remains the returned count (backward compatible).
        """
        page_meta = self._page_meta(run_id)
        seen: set[tuple[str, int, int]] = set()
        tasks: list[PlannedTask] = []
        skips: Counter = Counter()
        inspected_cells, inspected_pages = self._followup_inspected_cells(visual_run_id)

        def _add(
            puid: str, pdf_x: float | None, pdf_y: float | None,
            role: str, key_id, priority: int,
        ) -> None:
            if puid not in page_meta:
                return
            gx = int(round(pdf_x / 64.0)) if pdf_x is not None else -999
            gy = int(round(pdf_y / 64.0)) if pdf_y is not None else -999
            k = (puid, gx, gy)
            if k in seen:
                skips["duplicate_cell"] += 1
                return
            # Anti-amplification: never re-crop a cell a follow-up already saw.
            if k in inspected_cells or (gx == -999 and puid in inspected_pages):
                skips["already_inspected"] += 1
                return
            seen.add(k)
            region = (
                {"anchor_x": float(pdf_x), "anchor_y": float(pdf_y)}
                if pdf_x is not None and pdf_y is not None else None
            )
            t = PlannedTask(
                task_kind=VTASK_REGION_DISCOVERY, page_uid=puid, region=region,
                context={
                    "render_role": "followup",
                    "followup_reason": role,
                    "source_observation": key_id,
                    "context_pt": context_pt,
                    "followup_policy_version": FOLLOWUP_POLICY_VERSION,
                },
                priority=priority, n_images=1,
            )
            t.compute_dedupe_key()
            tasks.append(t)

        # 1. Failed discovery tiles (the strongest concrete gap).
        for row in self.db.conn.execute(
            "SELECT page_uid, region_json, task_id FROM visual_tasks "
            "WHERE visual_run_id = ? AND status = 'failed' "
            "AND task_kind IN ('page_overview','tile','region_discovery')",
            (visual_run_id,),
        ):
            region = {}
            if row["region_json"]:
                try:
                    region = _json.loads(row["region_json"]) or {}
                except ValueError:
                    region = {}
            rect = region.get("pdf_rect") or []
            cx = (float(rect[0]) + float(rect[2])) / 2 if len(rect) == 4 else None
            cy = (float(rect[1]) + float(rect[3])) / 2 if len(rect) == 4 else None
            _add(row["page_uid"], cx, cy, "failed_task", row["task_id"],
                 FOLLOWUP_PRIORITY["failed_task"])

        # 2. Observations the validator could not support (low-trust only).
        obs_status_ph = ",".join("?" for _ in FOLLOWUP_NEEDS_INSPECTION_STATUSES)
        for row in self.db.conn.execute(
            "SELECT page_uid, pdf_x0, pdf_y0, observation_id FROM visual_observations "
            "WHERE visual_run_id = ? AND requires_further_inspection = 1 "
            f"AND validation_status IN ({obs_status_ph})",
            (visual_run_id, *FOLLOWUP_NEEDS_INSPECTION_STATUSES),
        ):
            _add(row["page_uid"], row["pdf_x0"], row["pdf_y0"],
                 "requires_inspection", row["observation_id"],
                 FOLLOWUP_PRIORITY["requires_inspection"])

        # 3. Model-requested regions still unresolved. A region asked for by a
        #    follow-up task itself is excluded (anti-amplification).
        for row in self.db.conn.execute(
            "SELECT r.page_uid, r.pdf_x0, r.pdf_y0, r.pdf_x1, r.pdf_y1, r.region_id, "
            "r.source FROM visual_regions r "
            "WHERE r.visual_run_id = ? AND r.status = ? "
            "AND (r.task_id IS NULL OR r.task_id NOT IN ("
            "  SELECT task_id FROM visual_tasks WHERE visual_run_id = ? "
            "  AND task_kind = ?))",
            (visual_run_id, REGION_REQUIRED, visual_run_id, VTASK_REGION_DISCOVERY),
        ):
            cx = cy = None
            if row["pdf_x0"] is not None and row["pdf_x1"] is not None:
                cx = (float(row["pdf_x0"]) + float(row["pdf_x1"])) / 2.0
            if row["pdf_y0"] is not None and row["pdf_y1"] is not None:
                cy = (float(row["pdf_y0"]) + float(row["pdf_y1"])) / 2.0
            role = (
                "comparison_missing_observation"
                if (row["source"] or "") == "comparison_missing_observation"
                else "model_requested_region"
            )
            _add(row["page_uid"], cx, cy, role, row["region_id"],
                 FOLLOWUP_PRIORITY[role])

        # 4. Pages with incomplete/unreadable coverage (weakest signal).
        incomplete_states = (
            COVERAGE_PARTIAL, COVERAGE_NOT_COVERED, COVERAGE_FAILED, COVERAGE_INCOMPLETE,
        )
        cov_ph = ",".join("?" for _ in incomplete_states)
        for row in self.db.conn.execute(
            "SELECT scope_key FROM visual_coverage WHERE visual_run_id = ? "
            f"AND scope_kind = 'page' AND status IN ({cov_ph})",
            (visual_run_id, *incomplete_states),
        ):
            _add(row["scope_key"], None, None, "incomplete_coverage",
                 row["scope_key"], FOLLOWUP_PRIORITY["incomplete_coverage"])

        tasks.sort(key=lambda t: (t.priority, t.page_uid or ""))

        # Per-page cap: keep the most concrete signals of each drawing.
        if per_page_cap is not None and per_page_cap >= 0:
            kept: list[PlannedTask] = []
            per_page: Counter = Counter()
            for t in tasks:
                puid = t.page_uid or ""
                if per_page[puid] >= per_page_cap:
                    skips["per_page_cap"] += 1
                    continue
                per_page[puid] += 1
                kept.append(t)
            tasks = kept

        if limit is not None:
            tasks = tasks[:limit]
        if stats is not None:
            stats["planned"] = len(tasks)
            stats["skipped_by_reason"] = dict(skips)
            stats["policy_version"] = FOLLOWUP_POLICY_VERSION
        return tasks

    def plan_effective_followups(
        self,
        run_id: str,
        visual_run_id: str,
        *,
        limit: int | None = None,
        context_pt: float = 320.0,
        dpi: float | None = None,
        max_pixels: int | None = None,
        per_page_cap: int | None = DEFAULT_FOLLOWUP_PER_PAGE_CAP,
        stats: dict | None = None,
    ) -> list[PlannedTask]:
        """Follow-up tasks that will render genuinely *different* evidence.

        The candidate set comes from :meth:`plan_followup_inspection`, which
        applies eligibility policy v2: only *concretely* unresolved targets (a
        failed discovery task, a validator low-trust read, a first-pass
        model-requested region, a comparison gap, or an unreadable page) are
        candidates, already-inspected cells are excluded, and each drawing is
        capped at ``per_page_cap`` crops per round.

        When ``stats`` is supplied it is populated by ``plan_followup_inspection``
        with the candidate count, the per-reason skip counts and the policy
        version, so a caller can report planned/skipped counts without running
        that scan a second time.

        A follow-up must never re-send an image the analysis already saw with the
        same question. Starting from :meth:`plan_followup_inspection`:

        * a task whose anchor yields a *strict sub-region* crop of its page is
          kept unchanged — it renders a targeted higher-resolution crop;
        * a task whose crop would clamp to (nearly) the whole page — an
          unanchored page, or an anchor too close to a small sheet's edges to
          crop — is only kept when the page can be split into higher-detail tiles
          by the existing :func:`plan_render_regions` infrastructure, and only
          when no strict anchored crop already covers that page. A page that
          renders readably as a single overview yields no new image, so its
          page-level follow-up is dropped and the unresolved coverage stays
          honestly partial.

        Generated tiles reuse the same region geometry as ``plan_discovery`` for
        the adaptive regime, so the persisted task key de-duplicates them against
        tiles already planned: when that happens no new work is enqueued and the
        run stops rather than repeating an inspection. The result is finite and
        deterministic; no new engine is introduced.
        """
        from .visual_rendering import context_rect_around, plan_render_regions

        planned = self.plan_followup_inspection(
            run_id, visual_run_id, limit=limit, context_pt=context_pt,
            per_page_cap=per_page_cap, stats=stats,
        )
        if not planned:
            return []

        page_meta = self._page_meta(run_id)
        label_heights = self._page_label_heights(run_id)

        def _frames(meta) -> list[tuple[float, float, float, float]]:
            """Candidate render frames for a page, rotating for /Rotate 90/270.

            Stored ``width_pt``/``height_pt`` are the *rotation-applied* page
            rect, while the renderer neutralises rotation before rendering, so
            the render frame may be the transposed rectangle. Returning every
            candidate lets the caller require a strict sub-region under all of
            them and stay conservative on rotated sheets.
            """
            width = float(meta["width_pt"] or 2384)
            height = float(meta["height_pt"] or 1684)
            frames = [(0.0, 0.0, width, height)]
            if int(meta.get("rotation") or 0) % 360 in (90, 270):
                frames.append((0.0, 0.0, height, width))
            return frames

        def _frame(meta) -> tuple[float, float, float, float]:
            # The first candidate matches plan_discovery's tiling frame.
            return _frames(meta)[0]

        def _crop_subregion(task: PlannedTask, meta) -> bool:
            """True when the follow-up renders a strict sub-region of its page.

            Conservative on rotated sheets: the crop must be a strict sub-region
            under *every* candidate render frame, so no frame interpretation can
            turn it into a whole-page re-render of an image already seen.
            """
            if meta is None:
                return False
            region = task.region or {}
            rect = region.get("pdf_rect")
            for frame in _frames(meta):
                width = frame[2] - frame[0]
                height = frame[3] - frame[1]
                if width <= 0 or height <= 0:
                    return False
                if rect and len(rect) >= 4:
                    area = abs(
                        (float(rect[2]) - float(rect[0]))
                        * (float(rect[3]) - float(rect[1]))
                    )
                elif (
                    region.get("anchor_x") is not None
                    and region.get("anchor_y") is not None
                ):
                    clip = context_rect_around(
                        frame, float(region["anchor_x"]), float(region["anchor_y"]),
                        context_pt=context_pt,
                    )
                    area = abs((clip[2] - clip[0]) * (clip[3] - clip[1]))
                else:
                    return False
                # A crop within ~2% of the whole page adds no resolution.
                if area >= 0.98 * width * height:
                    return False
            return True

        def _anchored(task: PlannedTask) -> bool:
            region = task.region or {}
            return (
                region.get("anchor_x") is not None
                or bool(region.get("pdf_rect"))
            )

        effective: list[PlannedTask] = []
        seen: set[str] = set()
        strict_pages: set[str] = set()
        # Pass 1: keep the follow-ups that render genuine targeted crops.
        for task in planned:
            if not task.page_uid or not _anchored(task):
                continue
            if not _crop_subregion(task, page_meta.get(task.page_uid)):
                continue
            key = task.dedupe_key or task.compute_dedupe_key()
            if key in seen:
                continue
            seen.add(key)
            strict_pages.add(task.page_uid)
            effective.append(task)

        # Pass 2: page-level follow-ups (unanchored, or anchor too central on a
        # small sheet to crop) become higher-detail tiles when the existing
        # tiling infrastructure can produce them.
        tiled_pages: set[str] = set()
        for task in planned:
            if not task.page_uid or task.page_uid in strict_pages:
                continue
            if _anchored(task) and _crop_subregion(task, page_meta.get(task.page_uid)):
                continue  # already kept in pass 1
            if task.page_uid in tiled_pages:
                continue
            meta = page_meta.get(task.page_uid)
            if meta is None:
                continue
            kwargs = {}
            if dpi is not None:
                kwargs["dpi"] = float(dpi)
            if max_pixels is not None:
                kwargs["max_pixels"] = int(max_pixels)
            render_plan = plan_render_regions(
                _frame(meta),
                label_height_pt=label_heights.get(task.page_uid, DEFAULT_LABEL_HEIGHT_PT),
                target_effective_px=MIN_EFFECTIVE_LABEL_PX,
                **kwargs,
            )
            if not render_plan.needs_tiling:
                # A whole-page re-render would be byte-identical to the overview.
                continue
            tiled_pages.add(task.page_uid)
            for tile in render_plan.tiles:
                generated = PlannedTask(
                    task_kind=VTASK_TILE,
                    page_uid=task.page_uid,
                    region={"pdf_rect": list(tile.rect)},
                    context={
                        **(task.context or {}),
                        "render_role": "tile",
                        "effective_label_px": round(tile.effective_label_px, 2),
                        "followup_from_unresolved_page": True,
                    },
                    priority=20, n_images=1,
                )
                generated.compute_dedupe_key()
                if generated.dedupe_key in seen:
                    continue
                seen.add(generated.dedupe_key)
                effective.append(generated)
        if limit is not None:
            effective = effective[:limit]
        return effective

    def followup_reconciliation(
        self,
        run_id: str,
        visual_run_id: str,
        *,
        per_page_cap: int | None = DEFAULT_FOLLOWUP_PER_PAGE_CAP,
    ) -> dict:
        """Classify pending follow-up tasks as keep/cancel under policy v2.

        **Read-only.** A pending ``region_discovery`` task is *kept* only when its
        own recorded provenance still represents a concrete unresolved signal:

        * ``requires_inspection`` — the source observation is still low-trust (the
          deterministic validator did not accept it);
        * ``failed_task`` — the source discovery task is still failed;
        * ``model_requested_region`` (free-text reason) — the source region is
          still ``required`` and was requested by a first-pass task (a region a
          follow-up itself requested is not re-scheduled);
        * ``incomplete_coverage`` — the page coverage is still incomplete.

        Candidates beyond ``per_page_cap`` per drawing (by reason priority) are
        also classified for cancellation, so one dense sheet cannot retain
        hundreds of crops.

        Returns a plan (never mutates state): ``keep``/``cancel`` task ids, counts,
        a per-reason breakdown and the policy version. Applying it is a separate,
        explicit, audited step so a dry run can be reviewed first.
        """
        status_ph = ",".join("?" for _ in FOLLOWUP_NEEDS_INSPECTION_STATUSES)
        low_obs = {
            int(r["observation_id"])
            for r in self.db.conn.execute(
                "SELECT observation_id FROM visual_observations "
                f"WHERE visual_run_id = ? AND validation_status IN ({status_ph})",
                (visual_run_id, *FOLLOWUP_NEEDS_INSPECTION_STATUSES),
            )
        }
        failed_tasks = {
            int(r["task_id"])
            for r in self.db.conn.execute(
                "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND status = 'failed'",
                (visual_run_id,),
            )
        }
        region_map = {
            int(r["region_id"]): (r["status"], r["task_id"])
            for r in self.db.conn.execute(
                "SELECT region_id, status, task_id FROM visual_regions WHERE visual_run_id = ?",
                (visual_run_id,),
            )
        }
        followup_task_ids = {
            int(r["task_id"])
            for r in self.db.conn.execute(
                "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND task_kind = ?",
                (visual_run_id, VTASK_REGION_DISCOVERY),
            )
        }
        incomplete_pages = {
            r["scope_key"]
            for r in self.db.conn.execute(
                "SELECT scope_key FROM visual_coverage WHERE visual_run_id = ? "
                "AND scope_kind = 'page' AND status IN (?,?,?,?)",
                (visual_run_id, COVERAGE_PARTIAL, COVERAGE_NOT_COVERED,
                 COVERAGE_FAILED, COVERAGE_INCOMPLETE),
            )
        }

        pending = self.db.conn.execute(
            "SELECT task_id, page_uid, context_json FROM visual_tasks "
            "WHERE visual_run_id = ? AND task_kind = ? AND status = 'pending' "
            "ORDER BY task_id",
            (visual_run_id, VTASK_REGION_DISCOVERY),
        ).fetchall()

        default_priority = FOLLOWUP_PRIORITY["model_requested_region"]
        candidates: list[tuple[int, int, str, str]] = []
        cancelled: Counter = Counter()
        for row in pending:
            try:
                ctx = _json.loads(row["context_json"]) if row["context_json"] else {}
            except ValueError:
                ctx = {}
            if not isinstance(ctx, dict):
                ctx = {}
            reason = ctx.get("followup_reason")
            src = ctx.get("source_observation")
            keep_reason: str | None = None
            drop_reason: str | None = None
            if reason == "failed_task":
                if src in failed_tasks:
                    keep_reason = "failed_task"
                else:
                    drop_reason = "source_failure_resolved"
            elif reason == "incomplete_coverage":
                if row["page_uid"] in incomplete_pages:
                    keep_reason = "incomplete_coverage"
                else:
                    drop_reason = "coverage_resolved"
            elif reason == "requires_inspection":
                if src in low_obs:
                    keep_reason = "requires_inspection"
                else:
                    drop_reason = "observation_now_supported"
            else:
                # model-requested region (free-text reason); ``src`` is a region id
                info = region_map.get(src) if isinstance(src, int) else None
                if info is None:
                    drop_reason = "region_gone"
                elif info[0] != REGION_REQUIRED:
                    drop_reason = "region_resolved"
                elif info[1] is not None and int(info[1]) in followup_task_ids:
                    drop_reason = "region_followup_derived"
                else:
                    keep_reason = "model_requested_region"
            if keep_reason is not None:
                candidates.append((
                    FOLLOWUP_PRIORITY.get(keep_reason, default_priority),
                    int(row["task_id"]), row["page_uid"] or "", keep_reason,
                ))
            else:
                cancelled[drop_reason] += 1

        candidates.sort()
        kept: list[int] = []
        kept_by_reason: Counter = Counter()
        per_page: Counter = Counter()
        for _priority, task_id, puid, keep_reason in candidates:
            if per_page_cap is not None and per_page_cap >= 0 and per_page[puid] >= per_page_cap:
                cancelled["per_page_cap"] += 1
                continue
            per_page[puid] += 1
            kept.append(task_id)
            kept_by_reason[keep_reason] += 1

        kept_set = set(kept)
        cancel_ids = [int(r["task_id"]) for r in pending if int(r["task_id"]) not in kept_set]
        return {
            "policy_version": FOLLOWUP_POLICY_VERSION,
            "per_page_cap": per_page_cap,
            "pending_total": len(pending),
            "keep": kept,
            "cancel": cancel_ids,
            "kept_by_reason": dict(kept_by_reason),
            "cancelled_by_reason": dict(cancelled),
        }

    def followup_estimate_for(
        self,
        run_id: str,
        visual_run_id: str,
        tasks: list[PlannedTask],
        *,
        stats: dict | None = None,
        max_rounds: int = 2,
    ) -> dict:
        """Operator-facing estimate for one already-planned follow-up round.

        Gate-3 data. Presents a proposed expansion honestly and in the units the
        operator can act on: additional tasks by kind and drawing, an estimated
        incremental cost (grounded in this run's *measured* per-crop cost), the
        cost already incurred, the rounds that remain, and the coverage
        consequence of declining the optional round. It never approves anything;
        it only describes the proposed round so a caller can gate on it.
        """
        by_kind: Counter = Counter(t.task_kind for t in tasks)
        by_page: Counter = Counter(t.page_uid for t in tasks if t.page_uid)
        row = self.db.conn.execute(
            "SELECT COUNT(*) n, AVG(u.cost_estimate) c FROM visual_usage u "
            "JOIN visual_tasks t ON t.task_id = u.task_id "
            "WHERE t.visual_run_id = ? AND t.task_kind = ?",
            (visual_run_id, VTASK_REGION_DISCOVERY),
        ).fetchone()
        per_crop = (
            float(row["c"]) if row and row["n"] and row["c"] is not None else None
        )
        spent_row = self.db.conn.execute(
            "SELECT COALESCE(SUM(cost_estimate), 0) s FROM visual_usage WHERE visual_run_id = ?",
            (visual_run_id,),
        ).fetchone()
        already_incurred = float(spent_row["s"]) if spent_row else 0.0
        used_row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM run_events WHERE run_id = ? AND kind = 'visual_followup_enqueued'",
            (run_id,),
        ).fetchone()
        rounds_used = int(used_row["n"]) if used_row else 0
        n = len(tasks)
        est_incremental = round(n * per_crop, 4) if per_crop is not None else None
        return {
            "policy_version": FOLLOWUP_POLICY_VERSION,
            "proposed_tasks": n,
            "by_kind": dict(by_kind),
            "by_page": dict(by_page),
            "skipped_by_reason": (stats or {}).get("skipped_by_reason", {}),
            "measured_per_crop_cost": per_crop,
            "estimated_incremental_cost": est_incremental,
            "already_incurred_cost": already_incurred,
            "rounds_used": rounds_used,
            "rounds_remaining": max(0, int(max_rounds) - rounds_used),
            "decline_consequence": (
                "Declining this optional round leaves the unresolved low-trust reads "
                "and model-requested regions recorded but un-cropped; page coverage "
                "stays honestly partial and no finding is fabricated from them."
            ),
            "note": "Cost figures are estimates grounded in this run's measured per-crop cost.",
        }

    def plan_candidate_verification(
        self, run_id: str, *, limit: int | None = None, finding_ids: list[int] | None = None
    ) -> list[PlannedTask]:
        from .findings_store import FindingsStore

        fstore = FindingsStore(self.db)
        identities = self._identities(run_id)
        rows = fstore.list_findings(run_id)
        tasks: list[PlannedTask] = []
        for f in rows:
            if finding_ids and int(f["finding_id"]) not in finding_ids:
                continue
            evidence = fstore.get_evidence(int(f["finding_id"]))
            source_page = None
            source_points: list[tuple[float, float]] = []
            target_pages: list[str] = []
            for e in evidence:
                if e["page_uid"] is None:
                    continue
                if e["side"] == "source":
                    source_page = source_page or e["page_uid"]
                    if e["x0"] is not None and e["y0"] is not None:
                        source_points.append((float(e["x0"]), float(e["y0"])))
                elif e["side"] == "target":
                    target_pages.append(e["page_uid"])
            drawings = fstore.get_finding_drawings(int(f["finding_id"]))
            for d in drawings:
                if d["relation"] == "target" and d["page_uid"]:
                    target_pages.append(d["page_uid"])
            target_page = target_pages[0] if target_pages else None
            if source_page is None:
                # Fall back to the first drawing linked to the finding.
                for d in drawings:
                    if d["page_uid"]:
                        source_page = d["page_uid"]
                        break
            if source_page is None:
                continue
            region = None
            if source_points:
                xs = [p[0] for p in source_points]
                ys = [p[1] for p in source_points]
                region = {
                    "anchor_x": sum(xs) / len(xs),
                    "anchor_y": sum(ys) / len(ys),
                }
            context = {
                "finding_id": int(f["finding_id"]),
                "finding_fingerprint": f["finding_fingerprint"],
                "rule_id": f["rule_id"],
                "category": f["category"],
                "title_is": f["title_is"],
                "summary_is": f["summary_is"],
                "severity": f["severity"],
                "confidence": f["confidence"],
                "target_identifier": f["source_identifier"],
                "target_identifiers": f["target_identifiers_json"],
                "source_drawing": (identities.get(source_page) or {}).get("full_identifier"),
                "target_drawing": (identities.get(target_page) or {}).get("full_identifier") if target_page else None,
                "target_available": target_page is not None,
            }
            t = PlannedTask(
                task_kind=VTASK_CANDIDATE_VERIFY, page_uid=source_page,
                target_page_uid=target_page, finding_id=int(f["finding_id"]),
                region=region, context=context, priority=5,
                n_images=2 if target_page else 1,
            )
            t.compute_dedupe_key()
            tasks.append(t)
        tasks.sort(key=lambda t: (t.priority, t.finding_id or 0))
        if limit is not None:
            tasks = tasks[:limit]
        return tasks

    def _comparison_pairs(self, run_id: str) -> list[dict]:
        """Distinct cross-drawing pairs from the relationship graph (deterministic)."""
        node = {n["node_id"]: n for n in self.store.iter_nodes(run_id)}
        identities = self._identities(run_id)
        pairs: dict[tuple[str, str], dict] = {}
        for e in self.store.iter_edges(run_id):
            if e["edge_type"] not in (EDGE_DRAWING_REFERENCES, EDGE_DRAWING_MENTIONS):
                continue
            src = node.get(e["src_node_id"])
            dst = node.get(e["dst_node_id"])
            if not src or not dst:
                continue
            a, b = src["page_uid"], dst["page_uid"]
            if not a or not b or a == b:
                continue
            key = (a, b)
            if key not in pairs:
                pairs[key] = {
                    "edge_id": e["edge_id"],
                    "reference_id": e["reference_id"],
                    "edge_type": e["edge_type"],
                    "basis": e["basis"],
                }
        out: list[dict] = []
        for (a, b), info in pairs.items():
            out.append({
                "source_page_uid": a,
                "target_page_uid": b,
                "info": info,
                "source_drawing": (identities.get(a) or {}).get("full_identifier"),
                "target_drawing": (identities.get(b) or {}).get("full_identifier"),
                "comparison_group": stable_hash(
                    "vcmpgrp", a, b, info["reference_id"] or 0,
                ),
            })
        out.sort(key=lambda p: (p["source_page_uid"], p["target_page_uid"]))
        return out

    def _pair_evidence(self, run_id: str, pair: dict):
        """Locate source/target crop anchors for a pair from persisted evidence."""
        from .visual_evidence import source_evidence, target_evidence

        ref_id = pair["info"].get("reference_id")
        src = source_evidence(
            self.db, run_id, pair["source_page_uid"], reference_id=ref_id,
        )
        tgt = target_evidence(
            self.db, run_id, pair["target_page_uid"],
            source_page_uid=pair["source_page_uid"],
            source_identifier=pair["source_drawing"],
            reference_id=ref_id,
        )
        return src, tgt

    @staticmethod
    def _region_for(loc) -> dict | None:
        if loc is None or not loc.located:
            return None
        return {
            "anchor_x": loc.anchor_x,
            "anchor_y": loc.anchor_y,
            "basis": loc.basis,
            "verified": loc.verified,
            "reference_id": loc.reference_id,
        }

    def resolved_pairs(self, run_id: str) -> list[dict]:
        """Resolve every cross-drawing pair's evidence once, deterministically.

        Called once per planning pass and shared by the extraction and
        cross-comparison planners so evidence/reference queries are not repeated.
        Content is identical to calling ``_comparison_pairs`` + ``_pair_evidence``
        + ``reference_context`` per pair; only the redundant queries are removed.
        """
        from .visual_evidence import reference_context

        out: list[dict] = []
        for pair in self._comparison_pairs(run_id):
            src, tgt = self._pair_evidence(run_id, pair)
            source_region = self._region_for(src)
            target_region = self._region_for(tgt)
            out.append({
                **pair,
                "src_loc": src,
                "tgt_loc": tgt,
                "source_region": source_region,
                "target_region": target_region,
                "target_located": target_region is not None,
                "reference_context": reference_context(
                    self.db, run_id, pair["info"]["reference_id"]
                ),
            })
        return out

    def plan_cross_comparisons(
        self, run_id: str, *, pairs: list[dict] | None = None,
        limit: int | None = None, max_regions: int = 40,
    ) -> list[PlannedTask]:
        """Crop-aware cross-drawing comparison tasks.

        Each task carries a high-resolution source crop and, where a reliable
        target-view location exists, a high-resolution target crop, in addition
        to whole-page context. When the target location is unknown it is left
        ``None`` (never guessed) and recorded in the task context.
        """
        resolved = pairs if pairs is not None else self.resolved_pairs(run_id)
        tasks: list[PlannedTask] = []
        for pair in resolved:
            src, tgt = pair["src_loc"], pair["tgt_loc"]
            source_region = pair["source_region"]
            target_region = pair["target_region"]
            target_located = pair["target_located"]
            context = {
                "edge_type": pair["info"]["edge_type"],
                "basis": pair["info"]["basis"],
                "reference_id": pair["info"]["reference_id"],
                "source_drawing": pair["source_drawing"],
                "target_drawing": pair["target_drawing"],
                "comparison_group": pair["comparison_group"],
                "source_evidence": src.to_dict() if src else {"located": False},
                "target_evidence": tgt.to_dict() if tgt else {"located": False},
                "source_region_known": source_region is not None,
                "target_region_known": target_located,
                "source_region": source_region,
                "target_region": target_region,
                "reference_context": pair["reference_context"],
                "limitations": (
                    [] if target_located else [
                        "no reliable target-view location; target shown as "
                        "whole-page context only"
                    ]
                ),
            }
            n_images = 2 + int(source_region is not None) + int(target_located)
            t = PlannedTask(
                task_kind=VTASK_CROSS_COMPARE,
                page_uid=pair["source_page_uid"],
                target_page_uid=pair["target_page_uid"],
                relationship_edge_id=pair["info"]["edge_id"],
                region=source_region, target_region=target_region,
                context=context, priority=30, n_images=n_images,
            )
            t.compute_dedupe_key()
            tasks.append(t)
        tasks.sort(key=lambda t: (t.priority, t.page_uid or "", t.target_page_uid or ""))
        if limit is not None:
            tasks = tasks[:limit]
        return tasks

    def plan_comparison_extractions(
        self, run_id: str, *, pairs: list[dict] | None = None,
        limit: int | None = None,
    ) -> list[PlannedTask]:
        """Per-side structured-observation extraction tasks (Phase 4D.1 §3 A/B).

        Two independent tasks are queued per cross-drawing pair so each side's
        observations are extracted from their own targeted crop, validated and
        persisted before the deterministic comparison runs. A target-side task
        with no reliable location renders whole-page context and records the
        limitation rather than inventing a crop.
        """
        resolved = pairs if pairs is not None else self.resolved_pairs(run_id)
        tasks: list[PlannedTask] = []
        for pair in resolved:
            src, tgt = pair["src_loc"], pair["tgt_loc"]
            source_region = pair["source_region"]
            target_region = pair["target_region"]
            base_context = {
                "edge_type": pair["info"]["edge_type"],
                "basis": pair["info"]["basis"],
                "reference_id": pair["info"]["reference_id"],
                "source_drawing": pair["source_drawing"],
                "target_drawing": pair["target_drawing"],
                "comparison_group": pair["comparison_group"],
                "reference_context": pair["reference_context"],
            }
            for role, page_uid, region, loc in (
                ("source", pair["source_page_uid"], source_region, src),
                ("target", pair["target_page_uid"], target_region, tgt),
            ):
                located = region is not None
                context = {
                    **base_context,
                    "comparison_role": role,
                    "this_drawing": (
                        pair["source_drawing"] if role == "source"
                        else pair["target_drawing"]
                    ),
                    "other_drawing": (
                        pair["target_drawing"] if role == "source"
                        else pair["source_drawing"]
                    ),
                    "region_located": located,
                    "evidence_basis": (loc.basis if loc else None),
                    "limitations": (
                        [] if located else [
                            "no reliable high-resolution crop for this side; "
                            "whole-page context only"
                        ]
                    ),
                }
                t = PlannedTask(
                    task_kind=VTASK_OBSERVATION_EXTRACT,
                    page_uid=page_uid, target_page_uid=pair["target_page_uid"],
                    relationship_edge_id=pair["info"]["edge_id"],
                    region=region, context=context,
                    priority=26, n_images=2 if located else 1,
                )
                t.compute_dedupe_key()
                tasks.append(t)
        tasks.sort(key=lambda t: (t.priority, t.page_uid or "", t.target_page_uid or ""))
        if limit is not None:
            tasks = tasks[:limit]
        return tasks

    def plan_skill_extractions(
        self, run_id: str, *, pairs: list[dict] | None = None,
        need_pages: set[str] | None = None, limit: int | None = None,
    ) -> list[PlannedTask]:
        """Phase 8: skill-bound structured extraction for the dimension skill.

        Scheduled only for pages the skill router selected where the drawing's
        *native* text does not already resolve comparable dimensions (so the
        model is a fallback, never a replacement for authoritative native
        evidence). The task reuses the pair's ``comparison_group``/``role`` so the
        existing deterministic comparison consumes the persisted observations
        unchanged. No other page is scheduled.
        """
        from .constants import (
            SKILL_DIMENSION_CONSISTENCY,
            SKILL_DIMENSION_CONSISTENCY_VERSION,
        )

        need = need_pages or set()
        if not need:
            return []
        resolved = pairs if pairs is not None else self.resolved_pairs(run_id)
        tasks: list[PlannedTask] = []
        for pair in resolved:
            src, tgt = pair["src_loc"], pair["tgt_loc"]
            source_region = pair["source_region"]
            target_region = pair["target_region"]
            base_context = {
                "edge_type": pair["info"]["edge_type"],
                "basis": pair["info"]["basis"],
                "reference_id": pair["info"]["reference_id"],
                "source_drawing": pair["source_drawing"],
                "target_drawing": pair["target_drawing"],
                "comparison_group": pair["comparison_group"],
                "reference_context": pair["reference_context"],
                "skill_id": SKILL_DIMENSION_CONSISTENCY,
                "skill_version": SKILL_DIMENSION_CONSISTENCY_VERSION,
                "extraction_contract": "dimension_individual",
            }
            for role, page_uid, region, loc in (
                ("source", pair["source_page_uid"], source_region, src),
                ("target", pair["target_page_uid"], target_region, tgt),
            ):
                if page_uid not in need:
                    continue
                located = region is not None
                context = {
                    **base_context,
                    "comparison_role": role,
                    "this_drawing": (
                        pair["source_drawing"] if role == "source"
                        else pair["target_drawing"]
                    ),
                    "other_drawing": (
                        pair["target_drawing"] if role == "source"
                        else pair["source_drawing"]
                    ),
                    "region_located": located,
                    "evidence_basis": (loc.basis if loc else None),
                }
                t = PlannedTask(
                    task_kind=VTASK_OBSERVATION_EXTRACT,
                    page_uid=page_uid, target_page_uid=pair["target_page_uid"],
                    relationship_edge_id=pair["info"]["edge_id"],
                    region=region, context=context, priority=26,
                    n_images=2 if located else 1,
                    skill_id=SKILL_DIMENSION_CONSISTENCY,
                    skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
                )
                t.compute_dedupe_key()
                tasks.append(t)
        tasks.sort(key=lambda t: (t.priority, t.page_uid or "", t.target_page_uid or ""))
        if limit is not None:
            tasks = tasks[:limit]
        return tasks


__all__ = [
    "VisualBudget",
    "PlannedTask",
    "PlanEstimate",
    "estimate_image_tokens",
    "estimate_plan",
    "budget_exceeded",
    "budget_has_limits",
    "VisualPlanner",
    "FOLLOWUP_POLICY_VERSION",
    "FOLLOWUP_NEEDS_INSPECTION_STATUSES",
    "FOLLOWUP_PRIORITY",
    "DEFAULT_FOLLOWUP_PER_PAGE_CAP",
]
