"""Persistence for the Phase 4 visual-analysis layer (schema v4).

All writes are scoped by ``visual_run_id`` and are additive: a new analysis pass
with a different model or prompt creates new rows and never touches the rows of
an earlier pass, the Phase 3 findings, or human review statuses.
"""

from __future__ import annotations

import json
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    REVIEW_UNREVIEWED,
    VTASK_CANCELLED,
    VTASK_COMPLETED,
    VTASK_FAILED,
    VTASK_PENDING,
    VTASK_RUNNING,
    VTASK_SKIPPED,
)
from .finding_provenance import merge_producer_finding, producer_key
from .messages.store import flush_pending as flush_message_index
from .storage import Database, utcnow


def _json(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


# The canonical ``run_pages -> run_files -> pages`` projection. Callers select a
# subset of these columns for their own workloads; the expensive join is defined
# once here so the three consumers (planner, controller, evidence builder) cannot
# drift apart. ``columns``/``order_by`` are code constants only, never user input.
PAGE_FILE_COLUMNS = (
    "rp.page_uid", "rp.page_index", "rf.rel_path", "rf.sha256", "rf.size_bytes",
    "p.width_pt", "p.height_pt", "p.rotation",
    "p.media_x0", "p.media_y0", "p.media_x1", "p.media_y1",
    "p.crop_x0", "p.crop_y0", "p.crop_x1", "p.crop_y1",
    "p.rect_x0", "p.rect_y0", "p.rect_x1", "p.rect_y1",
)


def page_file_index(db: Database, run_id: str, *, columns=None, order_by: str | None = None) -> dict[str, dict]:
    """Return ``{page_uid: row}`` for a run's pages and their source files.

    ``columns`` defaults to the full :data:`PAGE_FILE_COLUMNS`; a caller may pass
    a narrower tuple to avoid fetching unused columns (no extra workload).
    """
    cols = ", ".join(columns) if columns else ", ".join(PAGE_FILE_COLUMNS)
    sql = (
        "SELECT " + cols + " FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "JOIN pages p ON p.page_uid = rp.page_uid "
        "WHERE rp.run_id = ?"
    )
    if order_by:
        sql += " ORDER BY " + order_by
    return {row["page_uid"]: dict(row) for row in db.conn.execute(sql, (run_id,))}


class VisualStore:
    def __init__(self, db: Database):
        self.db = db

    # -- visual runs --------------------------------------------------------
    def create_visual_run(
        self,
        visual_run_id: str,
        run_id: str,
        phase: str,
        *,
        provider: str | None,
        model: str | None,
        model_version: str | None,
        prompt_version: str,
        response_schema_version: str,
        visual_rule_version: str,
        engine_version: str,
        schema_version: int,
        visual_config: dict | None,
        manifest_fingerprint: str | None,
        index_digest: str | None,
        detection_id: str | None,
        authorized: bool,
        is_live: bool,
        budget: dict | None,
        status: str,
        notes: str | None = None,
        skills_enabled: bool = False,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_runs (visual_run_id, run_id, phase, status, provider,
                    model, model_version, prompt_version, response_schema_version,
                    visual_rule_version, visual_config_json, manifest_fingerprint,
                    index_digest, detection_id, engine_version, schema_version, authorized,
                    is_live, budget_json, started_at, notes, skills_enabled)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, phase, status, provider, model, model_version,
                    prompt_version, response_schema_version, visual_rule_version,
                    _json(visual_config), manifest_fingerprint, index_digest, detection_id,
                    engine_version, schema_version, int(authorized), int(is_live),
                    _json(budget), utcnow(), notes, int(bool(skills_enabled)),
                ),
            )

    def get_visual_run(self, visual_run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM visual_runs WHERE visual_run_id = ?", (visual_run_id,)
        ).fetchone()

    def latest_visual_run(self, run_id: str, phase: str | None = None):
        if phase:
            return self.db.conn.execute(
                "SELECT * FROM visual_runs WHERE run_id = ? AND phase = ? "
                "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
                (run_id, phase),
            ).fetchone()
        return self.db.conn.execute(
            "SELECT * FROM visual_runs WHERE run_id = ? "
            "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
            (run_id,),
        ).fetchone()

    def list_visual_runs(self, run_id: str) -> list:
        return self.db.conn.execute(
            "SELECT * FROM visual_runs WHERE run_id = ? ORDER BY started_at DESC",
            (run_id,),
        ).fetchall()

    def set_visual_run_status(self, visual_run_id: str, status: str, completed: bool = False) -> None:
        with self.db.transaction() as cur:
            if completed:
                cur.execute(
                    "UPDATE visual_runs SET status = ?, completed_at = ? WHERE visual_run_id = ?",
                    (status, utcnow(), visual_run_id),
                )
            else:
                # Clearing ``completed_at`` on any non-completed status keeps the
                # invariant "a run with outstanding work never carries a
                # completion stamp" — e.g. a completed run that is later resumed,
                # paused or blocked must not retain a stale timestamp.
                cur.execute(
                    "UPDATE visual_runs SET status = ?, completed_at = NULL "
                    "WHERE visual_run_id = ?",
                    (status, visual_run_id),
                )

    # -- model config snapshot ----------------------------------------------
    def snapshot_model_config(
        self, visual_run_id: str, config: dict, capabilities: dict | None
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_model_configs (visual_run_id, provider, model,
                    model_version, endpoint_host, params_json, prompt_version,
                    response_schema_version, capabilities_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, config.get("provider"), config.get("model"),
                    config.get("params", {}).get("model_version"),
                    config.get("endpoint_host"),
                    _json({k: v for k, v in (config.get("params") or {}).items()
                           if k not in {"responses"}}),
                    config.get("prompt_version") or config.get("prompt_version"),
                    config.get("response_schema_version") or config.get("response_schema_version"),
                    _json(capabilities), utcnow(),
                ),
            )

    # -- tasks --------------------------------------------------------------
    def enqueue_tasks(self, visual_run_id: str, run_id: str, tasks: Sequence[Any]) -> int:
        inserted = 0
        now = utcnow()
        with self.db.transaction() as cur:
            for t in tasks:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO visual_tasks (visual_run_id, run_id, task_kind,
                        page_uid, target_page_uid, finding_id, relationship_edge_id,
                        region_json, context_json, priority, status, dedupe_key, created_at,
                        skill_id, skill_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        visual_run_id, run_id, t.task_kind, t.page_uid, t.target_page_uid,
                        t.finding_id, t.relationship_edge_id, _json(t.region),
                        _json(t.context), t.priority, VTASK_PENDING, t.dedupe_key, now,
                        getattr(t, "skill_id", None), getattr(t, "skill_version", None),
                    ),
                )
                inserted += cur.rowcount
        return inserted

    def pending_tasks(
        self, visual_run_id: str, *, limit: int | None = None,
        task_kinds: Sequence[str] | None = None, include_failed: bool = False,
    ) -> list:
        statuses = [VTASK_PENDING] + ([VTASK_FAILED] if include_failed else [])
        placeholders = ",".join("?" for _ in statuses)
        sql = (
            f"SELECT * FROM visual_tasks WHERE visual_run_id = ? AND status IN ({placeholders})"
        )
        params: list = [visual_run_id, *statuses]
        if task_kinds:
            ph = ",".join("?" for _ in task_kinds)
            sql += f" AND task_kind IN ({ph})"
            params.extend(task_kinds)
        sql += " ORDER BY priority, task_id"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def claim_task(self, task_id: int) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE visual_tasks SET status = ?, claimed_at = ?, attempts = attempts + 1 "
                "WHERE task_id = ?",
                (VTASK_RUNNING, utcnow(), task_id),
            )

    def next_pending_priority(self, visual_run_id: str) -> int | None:
        """Lowest priority number that still has a pending task (the open wave)."""
        row = self.db.conn.execute(
            "SELECT MIN(priority) p FROM visual_tasks WHERE visual_run_id = ? AND status = ?",
            (visual_run_id, VTASK_PENDING),
        ).fetchone()
        return int(row["p"]) if row is not None and row["p"] is not None else None

    def claim_next_pending(self, visual_run_id: str, *, priority: int | None = None):
        """Atomically claim the next pending task and return its row (or ``None``).

        ``BEGIN IMMEDIATE`` takes the WAL write lock for the whole
        select-then-update, so two worker connections can never observe and claim
        the same row: the update's ``status = 'pending'`` guard and rowcount
        check make the claim exactly-once even if that assumption is ever
        weakened. Ordering (``priority, task_id``) preserves the deterministic
        work order the serial loop used.
        """
        with self.db.transaction() as cur:
            sql = (
                "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND status = ?"
            )
            params: list = [visual_run_id, VTASK_PENDING]
            if priority is not None:
                sql += " AND priority = ?"
                params.append(int(priority))
            sql += " ORDER BY priority, task_id LIMIT 1"
            row = cur.execute(sql, tuple(params)).fetchone()
            if row is None:
                return None
            task_id = int(row["task_id"])
            cur.execute(
                "UPDATE visual_tasks SET status = ?, claimed_at = ?, attempts = attempts + 1 "
                "WHERE task_id = ? AND status = ?",
                (VTASK_RUNNING, utcnow(), task_id, VTASK_PENDING),
            )
            if cur.rowcount != 1:
                return None
            claimed = cur.execute(
                "SELECT * FROM visual_tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        return claimed

    def retry_task_count(self, visual_run_id: str) -> int:
        """Tasks that have been attempted more than once (a retried/requeued task)."""
        row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? AND attempts > 1",
            (visual_run_id,),
        ).fetchone()
        return int(row["n"]) if row is not None else 0

    def complete_task(self, task_id: int) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE visual_tasks SET status = ?, completed_at = ?, error = NULL WHERE task_id = ?",
                (VTASK_COMPLETED, utcnow(), task_id),
            )

    def fail_task(self, task_id: int, error: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE visual_tasks SET status = ?, completed_at = ?, error = ? WHERE task_id = ?",
                (VTASK_FAILED, utcnow(), error[:1000], task_id),
            )

    def skip_task(self, task_id: int, reason: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE visual_tasks SET status = ?, completed_at = ?, error = ? WHERE task_id = ?",
                (VTASK_SKIPPED, utcnow(), reason[:1000], task_id),
            )

    def cancel_pending_tasks(self, visual_run_id: str, task_ids: Sequence[int], reason: str) -> int:
        """Cancel specific *pending* tasks, leaving every other state untouched.

        Used only by the auditable follow-up reconciliation: a pending task the
        corrected eligibility policy no longer selects is marked ``cancelled``
        (never deleted, never rewritten if it has already started). The
        ``status = pending`` guard makes the operation exactly-once and safe to
        re-run: a task that already ran, failed or was cancelled is not touched.
        """
        ids = [int(t) for t in task_ids]
        if not ids:
            return 0
        note = (reason or "")[:1000]
        cancelled = 0
        now = utcnow()
        with self.db.transaction() as cur:
            for task_id in ids:
                cur.execute(
                    "UPDATE visual_tasks SET status = ?, completed_at = ?, error = ? "
                    "WHERE task_id = ? AND visual_run_id = ? AND status = ?",
                    (VTASK_CANCELLED, now, note, task_id, visual_run_id, VTASK_PENDING),
                )
                cancelled += cur.rowcount
        return cancelled

    def reset_running_tasks(self, visual_run_id: str) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE visual_tasks SET status = ?, claimed_at = NULL "
                "WHERE visual_run_id = ? AND status = ?",
                (VTASK_PENDING, visual_run_id, VTASK_RUNNING),
            )
            return cur.rowcount

    def get_task(self, task_id: int):
        return self.db.conn.execute(
            "SELECT * FROM visual_tasks WHERE task_id = ?", (task_id,)
        ).fetchone()

    def task_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? GROUP BY status",
            (visual_run_id,),
        ).fetchall()
        return {r["status"]: int(r["n"]) for r in rows}

    def interrupted_task_ids(self, visual_run_id: str) -> list[int]:
        """Task ids that were claimed at least once but are not in a terminal
        state.

        A ``running`` status (after a crash/stop) or a ``pending`` status with
        ``attempts > 0`` (after recovery) both mean an in-flight request was
        interrupted without a durable response. These are recoverable, not
        silently successful, and must be surfaced honestly.
        """
        rows = self.db.conn.execute(
            "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND attempts > 0 "
            "AND status IN (?, ?) ORDER BY task_id",
            (visual_run_id, VTASK_RUNNING, VTASK_PENDING),
        ).fetchall()
        return [int(r["task_id"]) for r in rows]

    def task_kind_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT task_kind, COUNT(*) n FROM visual_tasks WHERE visual_run_id = ? GROUP BY task_kind",
            (visual_run_id,),
        ).fetchall()
        return {r["task_kind"]: int(r["n"]) for r in rows}

    def task_kind_status_counts(self, visual_run_id: str) -> dict[str, dict[str, int]]:
        """Per-kind status counts, e.g. ``{"cross_compare": {"completed": 3}}``."""
        rows = self.db.conn.execute(
            "SELECT task_kind, status, COUNT(*) n FROM visual_tasks "
            "WHERE visual_run_id = ? GROUP BY task_kind, status",
            (visual_run_id,),
        ).fetchall()
        out: dict[str, dict[str, int]] = {}
        for r in rows:
            out.setdefault(r["task_kind"], {})[r["status"]] = int(r["n"])
        return out

    # -- renders ------------------------------------------------------------
    def record_render(self, visual_run_id: str, task_id: int | None, image, stored_path: str) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_renders (visual_run_id, task_id, page_uid, render_kind, dpi,
                    zoom, crop_x0, crop_y0, crop_x1, crop_y1, page_x0, page_y0, page_x1, page_y1,
                    page_width, page_height, rotation, cropbox_json, mediabox_json, img_width,
                    img_height, image_sha256, image_path, approximate, transform_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, task_id, image.page_uid, image.render_kind, image.dpi,
                    image.zoom, *image.clip, *image.page_rect, image.page_width,
                    image.page_height, image.rotation, _json(list(image.cropbox)),
                    _json(list(image.mediabox)), image.img_width, image.img_height,
                    image.image_sha256, stored_path, int(image.approximate),
                    _json(image.transform_metadata()), utcnow(),
                ),
            )
            return int(cur.lastrowid)

    def get_render(self, render_id: int):
        return self.db.conn.execute(
            "SELECT * FROM visual_renders WHERE render_id = ?", (render_id,)
        ).fetchone()

    # -- observations -------------------------------------------------------
    def record_observation(
        self, visual_run_id: str, run_id: str, *, task_id: int | None, render_id: int | None,
        page_uid: str, source_identifier: str | None, obs, provider: str | None,
        model: str | None, prompt_version: str, response_schema_version: str,
        input_fingerprint: str, skill_id: str | None = None,
        skill_version: str | None = None, region_json: Any | None = None,
    ) -> int | None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO visual_observations (visual_run_id, run_id, task_id,
                    render_id, page_uid, source_identifier, observation_type, view_label,
                    text_seen, target_identifier, target_page_uid, region_json, image_x0,
                    image_y0, image_x1, image_y1, pdf_x0, pdf_y0, pdf_x1, pdf_y1,
                    coordinate_approximate, evidence_text, comparison_json, uncertainty,
                    confidence, explanation_is, requires_further_inspection, provider, model,
                    prompt_version, response_schema_version, input_fingerprint,
                    validation_status, validation_note, observation_fingerprint, created_at,
                    comparison_type, element_identifier, property_name, unit, datum,
                    normalized_value_json, comparison_group, comparison_role,
                    skill_id, skill_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, task_id, render_id, page_uid, source_identifier,
                    obs.observation_type, getattr(obs, "view_label", None),
                    getattr(obs, "text_seen", None), getattr(obs, "target_identifier", None),
                    getattr(obs, "target_page_uid", None), _json(region_json),
                    getattr(obs, "image_x", None), getattr(obs, "image_y", None), None, None,
                    getattr(obs, "pdf_x", None), getattr(obs, "pdf_y", None), None, None,
                    int(getattr(obs, "coordinate_approximate", 1)),
                    getattr(obs, "evidence_text", None),
                    _json(getattr(obs, "comparison", None) or {}),
                    getattr(obs, "uncertainty", None), getattr(obs, "confidence", None),
                    getattr(obs, "explanation_is", None),
                    int(bool(getattr(obs, "requires_further_inspection", False))),
                    provider, model, prompt_version, response_schema_version,
                    input_fingerprint, getattr(obs, "validation_status", ""),
                    getattr(obs, "validation_note", None), obs.fingerprint, utcnow(),
                    getattr(obs, "comparison_type", None),
                    getattr(obs, "element_identifier", None),
                    getattr(obs, "property_name", None),
                    getattr(obs, "unit", None),
                    getattr(obs, "datum", None),
                    _json(getattr(obs, "normalized_value", None)),
                    getattr(obs, "comparison_group", None),
                    getattr(obs, "comparison_role", None),
                    skill_id, skill_version,
                ),
            )
            return int(cur.lastrowid) if cur.rowcount else None

    def record_symbol(self, visual_run_id: str, observation_id: int | None, page_uid: str, sym) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_symbols (visual_run_id, observation_id, page_uid,
                    symbol_kind, label, x0, y0, x1, y1, view_context, confidence,
                    validation_status, validation_note, requires_further_inspection, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, observation_id, page_uid, sym.symbol_kind, sym.label,
                    sym.pdf_x, sym.pdf_y, None, None, sym.view_context, sym.confidence,
                    getattr(sym, "validation_status", None),
                    getattr(sym, "validation_note", None),
                    int(bool(getattr(sym, "requires_further_inspection", False))),
                    utcnow(),
                ),
            )

    def record_anchor(
        self, visual_run_id: str, observation_id: int | None, render_id: int | None,
        anchor_kind: str, anchor_text: str | None, pdf_rect: tuple | None,
        validation_status: str, anchor_key: str,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO visual_evidence_anchors (visual_run_id, observation_id,
                    render_id, anchor_kind, anchor_text, pdf_x0, pdf_y0, pdf_x1, pdf_y1,
                    approximate, validation_status, anchor_key, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (
                    visual_run_id, observation_id, render_id, anchor_kind, anchor_text,
                    *(pdf_rect or (None, None, None, None)), validation_status, anchor_key,
                    utcnow(),
                ),
            )

    # -- model responses / usage / errors ----------------------------------
    def record_model_response(
        self, visual_run_id: str, task_id: int | None, attempt: int,
        request_fingerprint: str, provider: str | None, model: str | None,
        http_status: int | None, ok: bool, transport_status: str | None,
        raw_response: str | None, parsed_ok: bool, validation_errors: list | None,
        usage: dict | None, latency_ms: int | None,
    ) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_model_responses (visual_run_id, task_id, attempt,
                    request_fingerprint, provider, model, http_status, ok, transport_status,
                    raw_response, parsed_ok, validation_errors_json, usage_json, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, task_id, attempt, request_fingerprint, provider, model,
                    http_status, int(ok), transport_status, raw_response, int(parsed_ok),
                    _json(validation_errors), _json(usage), latency_ms, utcnow(),
                ),
            )
            return int(cur.lastrowid)

    def mark_model_response_parsed(
        self, response_id: int, parsed_ok: bool = True,
        validation_errors: list | None = None,
    ) -> None:
        """Record the final parse/validation outcome on an already-stored response.

        The response row is inserted immediately after the provider call (so a
        malformed payload is never lost even if parsing raises), with
        ``parsed_ok = 0``; this updates that same row once the structured
        response has been parsed, so ``parsed_ok`` honestly distinguishes a
        successfully parsed response from an unsuccessful one. It is never a
        silent retry: a failed attempt keeps ``parsed_ok = 0`` and its own row.
        """
        with self.db.transaction() as cur:
            if validation_errors is None:
                cur.execute(
                    "UPDATE visual_model_responses SET parsed_ok = ? WHERE response_id = ?",
                    (int(parsed_ok), int(response_id)),
                )
            else:
                cur.execute(
                    "UPDATE visual_model_responses SET parsed_ok = ?, validation_errors_json = ? "
                    "WHERE response_id = ?",
                    (int(parsed_ok), _json(validation_errors), int(response_id)),
                )

    def record_usage(
        self, visual_run_id: str, task_id: int | None, provider: str | None,
        model: str | None, usage: dict, cost: float | None, currency: str | None,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_usage (visual_run_id, task_id, provider, model,
                    input_tokens, output_tokens, total_tokens, images, cost_estimate,
                    currency, raw_usage_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, task_id, provider, model,
                    usage.get("input_tokens"), usage.get("output_tokens"),
                    usage.get("total_tokens"), usage.get("images"),
                    cost if cost is not None else usage.get("cost_estimate"),
                    currency if currency is not None else usage.get("currency"),
                    _json(usage.get("raw")), utcnow(),
                ),
            )

    def record_task_error(
        self, visual_run_id: str, task_id: int | None, attempt: int,
        error_type: str, message: str,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_task_errors (visual_run_id, task_id, attempt,
                    error_type, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (visual_run_id, task_id, attempt, error_type, message[:2000], utcnow()),
            )

    def usage_totals(self, visual_run_id: str) -> dict:
        row = self.db.conn.execute(
            """
            SELECT COALESCE(SUM(input_tokens),0) it, COALESCE(SUM(output_tokens),0) ot,
                   COALESCE(SUM(total_tokens),0) tt, COALESCE(SUM(images),0) im,
                   COALESCE(SUM(cost_estimate),0.0) cost, COUNT(*) n
            FROM visual_usage WHERE visual_run_id = ?
            """,
            (visual_run_id,),
        ).fetchone()
        currency_row = self.db.conn.execute(
            "SELECT currency FROM visual_usage WHERE visual_run_id = ? AND currency IS NOT NULL LIMIT 1",
            (visual_run_id,),
        ).fetchone()
        return {
            "records": int(row["n"]),
            "input_tokens": int(row["it"]),
            "output_tokens": int(row["ot"]),
            "total_tokens": int(row["tt"]),
            "images": int(row["im"]),
            "cost": float(row["cost"]),
            "currency": currency_row["currency"] if currency_row else None,
        }

    # -- comparisons --------------------------------------------------------
    def record_comparison(
        self, visual_run_id: str, run_id: str, *, source_page_uid: str | None,
        target_page_uid: str | None, relationship_edge_id: int | None,
        both_sides_examined: bool, cmp, observation_id: int | None,
        comparison_kind: str = "cross_drawing",
        comparison_type: str | None = None,
        deterministic_outcome: str | None = None,
        disagreement_status: str | None = None,
        deterministic: dict | None = None,
        rule_version: str | None = None,
        comparison_state: str | None = None,
        completeness: dict | None = None,
        source_observation_id: int | None = None,
        target_observation_id: int | None = None,
        followup_required: bool = False,
        source_region: dict | None = None,
        target_region: dict | None = None,
        skill_id: str | None = None,
        skill_version: str | None = None,
    ) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_comparisons (visual_run_id, run_id, comparison_kind,
                    source_page_uid, target_page_uid, relationship_edge_id, both_sides_examined,
                    outcome, confidence, explanation_is, source_value, target_value,
                    limitations_is, observation_id, comparison_type, deterministic_outcome,
                    disagreement_status, deterministic_json, rule_version, comparison_state,
                    completeness_json, source_observation_id, target_observation_id,
                    followup_required, source_region_json, target_region_json, created_at,
                    skill_id, skill_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, comparison_kind, source_page_uid, target_page_uid,
                    relationship_edge_id, int(both_sides_examined), cmp.outcome,
                    cmp.confidence, cmp.explanation_is, cmp.source_value, cmp.target_value,
                    cmp.limitations_is, observation_id, comparison_type,
                    deterministic_outcome, disagreement_status, _json(deterministic),
                    rule_version, comparison_state, _json(completeness),
                    source_observation_id, target_observation_id,
                    int(bool(followup_required)), _json(source_region), _json(target_region),
                    utcnow(), skill_id, skill_version,
                ),
            )
            return int(cur.lastrowid)

    def record_comparison_once(
        self, visual_run_id: str, run_id: str, *, source_page_uid: str | None,
        target_page_uid: str | None, relationship_edge_id: int | None,
        both_sides_examined: bool, cmp, observation_id: int | None,
        comparison_kind: str = "cross_drawing",
        comparison_type: str | None = None,
        deterministic_outcome: str | None = None,
        disagreement_status: str | None = None,
        deterministic: dict | None = None,
        rule_version: str | None = None,
        comparison_state: str | None = None,
        completeness: dict | None = None,
        source_observation_id: int | None = None,
        target_observation_id: int | None = None,
        followup_required: bool = False,
        source_region: dict | None = None,
        target_region: dict | None = None,
        skill_id: str | None = None,
        skill_version: str | None = None,
    ) -> tuple[int, bool, str]:
        """Record a comparison once, keyed by its deterministic identity.

        The durable V2 comparison identity is carried in ``deterministic`` (its
        ``comparison_key``). A single ``BEGIN IMMEDIATE`` transaction performs the
        existence check and the insert, so replaying the same logical evidence
        pair can never append a second comparison record. Returns
        ``(comparison_id, inserted, actual_visual_run_id)``; a replay inside the
        same visual run returns the existing row's id and container, never the
        requested one. Historical rows are never rewritten.

        V1 native comparison rows are generation-scoped: when a *new* comparison
        visual run re-admits the same deterministic claim (for example after an
        index-rule re-index supersedes the old run), a new row is inserted under
        the current run so the claim is not left in a stale container. V2 and
        provider rows keep cross-run dedupe so a resume or retry cannot
        duplicate work.
        """
        deterministic = deterministic or {}
        encoded = _json(deterministic)
        with self.db.transaction() as cur:
            row = cur.execute(
                "SELECT comparison_id, visual_run_id FROM visual_comparisons "
                "WHERE run_id = ? AND comparison_kind = ? "
                "AND deterministic_json = ? ORDER BY comparison_id DESC LIMIT 1",
                (run_id, comparison_kind, encoded),
            ).fetchone()
            if row is not None:
                existing_run = str(row["visual_run_id"])
                # V1 native comparison rows are generation-scoped. When a new
                # comparison visual run re-admits the same claim (for example
                # after an index-rule re-index, where the old run is superseded),
                # the claim must be current under the new run instead of being
                # left in a stale container. A replay inside the same run still
                # deduplicates. V2/provider rows keep cross-run dedupe so a
                # resume or retry can never duplicate work.
                if not (
                    comparison_kind == "v1_native_dimension_consistency"
                    and existing_run != str(visual_run_id)
                ):
                    return (
                        int(row["comparison_id"]),
                        False,
                        existing_run,
                    )
            cur.execute(
                """
                INSERT INTO visual_comparisons (visual_run_id, run_id, comparison_kind,
                    source_page_uid, target_page_uid, relationship_edge_id, both_sides_examined,
                    outcome, confidence, explanation_is, source_value, target_value,
                    limitations_is, observation_id, comparison_type, deterministic_outcome,
                    disagreement_status, deterministic_json, rule_version, comparison_state,
                    completeness_json, source_observation_id, target_observation_id,
                    followup_required, source_region_json, target_region_json, created_at,
                    skill_id, skill_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, comparison_kind, source_page_uid, target_page_uid,
                    relationship_edge_id, int(both_sides_examined), cmp.outcome,
                    cmp.confidence, cmp.explanation_is, cmp.source_value, cmp.target_value,
                    cmp.limitations_is, observation_id, comparison_type,
                    deterministic_outcome, disagreement_status, encoded,
                    rule_version, comparison_state, _json(completeness),
                    source_observation_id, target_observation_id,
                    int(bool(followup_required)), _json(source_region), _json(target_region),
                    utcnow(), skill_id, skill_version,
                ),
            )
            return int(cur.lastrowid), True, visual_run_id

    # -- engineering-skill provenance --------------------------------------
    def record_skill_run(
        self, visual_run_id: str, run_id: str, *, skill_id: str, skill_version: str,
        status: str, parameters: dict | None = None, observations: int = 0,
        comparisons: int = 0, candidates: int = 0, detail: dict | None = None,
        completed: bool = True,
    ) -> int:
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_skill_runs (visual_run_id, run_id, skill_id,
                    skill_version, status, parameters_json, observations, comparisons,
                    candidates, detail_json, created_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, skill_id, skill_version, status,
                    _json(parameters), int(observations), int(comparisons),
                    int(candidates), _json(detail), now, now if completed else None,
                ),
            )
            return int(cur.lastrowid)

    def find_skill_run(self, visual_run_id: str, skill_id: str):
        return self.db.conn.execute(
            "SELECT * FROM visual_skill_runs WHERE visual_run_id = ? AND skill_id = ? "
            "ORDER BY skill_run_id DESC LIMIT 1",
            (visual_run_id, skill_id),
        ).fetchone()

    def list_comparisons(self, run_id: str, visual_run_id: str | None = None) -> list:
        sql = "SELECT * FROM visual_comparisons WHERE run_id = ?"
        params: list = [run_id]
        if visual_run_id:
            sql += " AND visual_run_id = ?"
            params.append(visual_run_id)
        sql += " ORDER BY comparison_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def disagreement_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT COALESCE(disagreement_status, 'not_cross_checked') s, COUNT(*) n "
            "FROM visual_comparisons WHERE visual_run_id = ? GROUP BY s",
            (visual_run_id,),
        ).fetchall()
        return {r["s"]: int(r["n"]) for r in rows}

    # -- Phase 3 candidate assessments -------------------------------------
    def upsert_assessment(
        self, visual_run_id: str, run_id: str, finding_id: int, finding_fingerprint: str,
        assessment, *, observation_id: int | None, provider: str | None, model: str | None,
        prompt_version: str, source_evidence: dict | None, target_evidence: dict | None,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_assessments (visual_run_id, run_id, finding_id,
                    finding_fingerprint, assessment, confidence, both_sides_examined,
                    observation_id, explanation_is, limitations_is, source_evidence_json,
                    target_evidence_json, provider, model, prompt_version, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(visual_run_id, finding_id) DO UPDATE SET
                    assessment = excluded.assessment, confidence = excluded.confidence,
                    both_sides_examined = excluded.both_sides_examined,
                    observation_id = excluded.observation_id,
                    explanation_is = excluded.explanation_is,
                    limitations_is = excluded.limitations_is,
                    source_evidence_json = excluded.source_evidence_json,
                    target_evidence_json = excluded.target_evidence_json,
                    provider = excluded.provider, model = excluded.model,
                    prompt_version = excluded.prompt_version
                """,
                (
                    visual_run_id, run_id, finding_id, finding_fingerprint,
                    assessment.assessment, assessment.confidence,
                    int(assessment.both_sides_examined), observation_id,
                    assessment.explanation_is, assessment.limitations_is,
                    _json(source_evidence), _json(target_evidence), provider, model,
                    prompt_version, utcnow(),
                ),
            )

    def list_assessments(self, run_id: str, visual_run_id: str | None = None) -> list:
        if visual_run_id:
            return self.db.conn.execute(
                "SELECT * FROM visual_assessments WHERE run_id = ? AND visual_run_id = ? "
                "ORDER BY finding_id", (run_id, visual_run_id),
            ).fetchall()
        return self.db.conn.execute(
            "SELECT * FROM visual_assessments WHERE run_id = ? ORDER BY finding_id", (run_id,)
        ).fetchall()

    def assessment_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT assessment, COUNT(*) n FROM visual_assessments WHERE visual_run_id = ? "
            "GROUP BY assessment", (visual_run_id,),
        ).fetchall()
        return {r["assessment"]: int(r["n"]) for r in rows}

    # -- visual findings ----------------------------------------------------
    def upsert_visual_finding(
        self, visual_run_id: str, run_id: str, *, fingerprint: str, category: str,
        confidence: str | None, severity: str | None, title_is: str, summary_is: str,
        detail_is: str | None, reviewer_action_is: str | None, uncertainty_is: str | None,
        source_identifier: str | None, source_page_uid: str | None,
        target_identifiers: list[str] | None, target_page_uids: list[str] | None,
        comparison: dict | None, observation_id: int | None, provider: str | None,
        model: str | None, prompt_version: str, response_schema_version: str,
        duplicate_of_finding_id: int | None, duplicate_group_key: str | None,
        skill_id: str | None = None, skill_version: str | None = None,
    ) -> tuple[int, bool]:
        """Insert or refresh one logical finding without losing producer evidence.

        The fingerprint identifies the engineering claim, not the producing
        pathway.  When a different producer refreshes the same claim, its evidence
        is merged into ``comparison_json.provenance_variants`` and the projected
        machine fields are chosen deterministically by evidence quality, not by
        write order.  A human review is preserved while the claim digest is
        unchanged; a materially changed machine claim invalidates the current
        review state and appends an explicit audit event.
        """
        now = utcnow()
        incoming = dict(comparison or {})
        incoming_producer = producer_key(
            incoming, provider=provider, skill_id=skill_id
        )
        with self.db.transaction() as cur:
            # EV-15B: persist the messages behind the Icelandic texts rendered so far.
            flush_message_index(cur, self.db)
            existing = cur.execute(
                "SELECT * FROM visual_findings WHERE run_id = ? AND fingerprint = ?",
                (run_id, fingerprint),
            ).fetchone()
            if existing is None:
                # Even the first producer's write is normalised into the same
                # provenance envelope, so a single-producer finding already has a
                # stable projection marker, claim digest and variant record.
                merged, canonical, _new_digest, _previous = merge_producer_finding(
                    existing_comparison=None,
                    existing_row=None,
                    incoming_comparison=incoming,
                    producer=incoming_producer,
                    provider=provider,
                    model=model,
                    prompt_version=prompt_version,
                    response_schema_version=response_schema_version,
                    skill_id=skill_id,
                    skill_version=skill_version,
                    category=category,
                    severity=severity,
                    confidence=confidence,
                    title_is=title_is,
                    summary_is=summary_is,
                    detail_is=detail_is,
                    uncertainty_is=uncertainty_is,
                )
                cur.execute(
                    """
                    INSERT INTO visual_findings (visual_run_id, run_id, fingerprint, category,
                        confidence, severity, title_is, summary_is, detail_is, reviewer_action_is,
                        uncertainty_is, source_identifier, source_page_uid, target_identifiers_json,
                        target_page_uids_json, comparison_json, observation_id, provider, model,
                        prompt_version, response_schema_version, review_status,
                        duplicate_of_finding_id, duplicate_group_key, created_at, updated_at,
                        skill_id, skill_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        visual_run_id, run_id, fingerprint,
                        canonical["category"] or category,
                        canonical["confidence"] or confidence,
                        canonical["severity"] or severity,
                        canonical["title_is"] or title_is,
                        canonical["summary_is"] or summary_is,
                        canonical["detail_is"] or detail_is,
                        reviewer_action_is,
                        canonical["uncertainty_is"] or uncertainty_is,
                        source_identifier, source_page_uid, _json(target_identifiers),
                        _json(target_page_uids), _json(merged), observation_id,
                        canonical["provider"] or provider,
                        canonical["model"] if canonical["model"] is not None else model,
                        canonical["prompt_version"] or prompt_version,
                        canonical["response_schema_version"] or response_schema_version,
                        REVIEW_UNREVIEWED,
                        duplicate_of_finding_id, duplicate_group_key, now, now,
                        canonical["skill_id"] or skill_id,
                        canonical["skill_version"] or skill_version,
                    ),
                )
                return int(cur.lastrowid), True
            vid = int(existing["visual_finding_id"])
            existing_row = {key: existing[key] for key in existing.keys()}
            try:
                existing_comparison = json.loads(
                    existing_row.get("comparison_json") or "{}"
                )
            except (TypeError, ValueError):
                existing_comparison = {}
            if not isinstance(existing_comparison, Mapping):
                existing_comparison = {}
            existing_producer = producer_key(
                existing_comparison,
                provider=existing_row.get("provider"),
                skill_id=existing_row.get("skill_id"),
            )
            merged, canonical, new_digest, previous_digest = merge_producer_finding(
                existing_comparison=existing_comparison,
                existing_row=existing_row,
                incoming_comparison=incoming,
                producer=incoming_producer,
                provider=provider,
                model=model,
                prompt_version=prompt_version,
                response_schema_version=response_schema_version,
                skill_id=skill_id,
                skill_version=skill_version,
                category=category,
                severity=severity,
                confidence=confidence,
                title_is=title_is,
                summary_is=summary_is,
                detail_is=detail_is,
                uncertainty_is=uncertainty_is,
            )
            # Preserve the container that first established the logical finding
            # across a producer switch; a same-producer replay moves it to the
            # latest container for that producer (the existing freshness rule).
            target_vrid = (
                visual_run_id
                if incoming_producer == existing_producer
                else str(existing_row.get("visual_run_id") or visual_run_id)
            )
            review_status = str(
                existing_row.get("review_status") or REVIEW_UNREVIEWED
            )
            review_note = existing_row.get("review_note")
            reviewed_by = existing_row.get("reviewed_by")
            reviewed_at = existing_row.get("reviewed_at")
            review_revision = int(existing_row.get("review_revision") or 0)
            invalidated = bool(
                review_status != REVIEW_UNREVIEWED
                and previous_digest
                and new_digest
                and previous_digest != new_digest
            )
            if invalidated:
                # The claim a human decided on changed. Preserve the historical
                # decision in the append-only review_events log and require a new
                # human confirmation for the current claim.
                review_revision += 1
                cur.execute(
                    """
                    INSERT INTO review_events (run_id, finding_kind, finding_id,
                        visual_run_id, finding_fingerprint, previous_status, new_status,
                        previous_note, note, reviewed_by, reviewed_at, expected_revision,
                        resulting_revision, origin, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, "visual_finding", vid,
                        existing_row.get("visual_run_id"), fingerprint,
                        review_status, REVIEW_UNREVIEWED, review_note,
                        "machine claim changed; previous review requires re-confirmation",
                        "machine:provenance", now, review_revision - 1,
                        review_revision, "machine_claim_changed", now,
                    ),
                )
                review_status = REVIEW_UNREVIEWED
                review_note = None
                reviewed_by = None
                reviewed_at = None
            cur.execute(
                """
                UPDATE visual_findings SET visual_run_id = ?, category = ?, confidence = ?,
                    severity = ?, title_is = ?, summary_is = ?, detail_is = ?,
                    reviewer_action_is = ?, uncertainty_is = ?, source_identifier = ?,
                    source_page_uid = ?, target_identifiers_json = ?, target_page_uids_json = ?,
                    comparison_json = ?, observation_id = ?, provider = ?, model = ?,
                    prompt_version = ?, response_schema_version = ?,
                    duplicate_of_finding_id = ?, duplicate_group_key = ?, updated_at = ?,
                    skill_id = ?, skill_version = ?, review_status = ?, review_note = ?,
                    reviewed_by = ?, reviewed_at = ?, review_revision = ?
                WHERE visual_finding_id = ?
                """,
                (
                    target_vrid,
                    canonical["category"] or category,
                    canonical["confidence"] or confidence,
                    canonical["severity"] or severity,
                    canonical["title_is"] or title_is,
                    canonical["summary_is"] or summary_is,
                    canonical["detail_is"] or detail_is,
                    reviewer_action_is,
                    canonical["uncertainty_is"] or uncertainty_is,
                    source_identifier, source_page_uid,
                    _json(target_identifiers), _json(target_page_uids),
                    _json(merged), observation_id,
                    canonical["provider"] or provider,
                    canonical["model"] if canonical["model"] is not None else model,
                    canonical["prompt_version"] or prompt_version,
                    canonical["response_schema_version"] or response_schema_version,
                    duplicate_of_finding_id, duplicate_group_key, now,
                    canonical["skill_id"] or skill_id,
                    canonical["skill_version"] or skill_version,
                    review_status, review_note, reviewed_by, reviewed_at,
                    review_revision, vid,
                ),
            )
            return vid, False

    def list_visual_findings(self, run_id: str, visual_run_id: str | None = None,
                             category: str | None = None) -> list:
        sql = "SELECT * FROM visual_findings WHERE run_id = ?"
        params: list = [run_id]
        if visual_run_id:
            sql += " AND visual_run_id = ?"
            params.append(visual_run_id)
        if category:
            sql += " AND category = ?"
            params.append(category)
        sql += " ORDER BY category, severity, visual_finding_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def get_visual_finding(self, visual_finding_id: int):
        return self.db.conn.execute(
            "SELECT * FROM visual_findings WHERE visual_finding_id = ?", (visual_finding_id,)
        ).fetchone()

    def set_visual_finding_review(
        self, visual_finding_id: int, review_status: str, note: str | None = None,
        reviewed_by: str | None = None,
    ) -> None:
        """Backward-compatible wrapper over the validated, audited review path."""
        from .review_mutation import apply_review, local_reviewer_identity

        row = self.get_visual_finding(visual_finding_id)
        if row is None:
            return
        apply_review(
            self.db,
            run_id=row["run_id"],
            finding_kind="visual_finding",
            finding_id=int(visual_finding_id),
            new_status=review_status,
            note=note,
            reviewed_by=reviewed_by or local_reviewer_identity(),
            allow_noop=True,
        )

    # -- links (graph extension) -------------------------------------------
    def record_link(
        self, visual_run_id: str, run_id: str, *, source_page_uid: str | None,
        target_identifier: str | None, target_page_uid: str | None, link_kind: str,
        observation_id: int | None, confidence: str | None,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_links (visual_run_id, run_id, source_page_uid,
                    target_identifier, target_page_uid, link_kind, observation_id, confidence, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, source_page_uid, target_identifier,
                    target_page_uid, link_kind, observation_id, confidence, utcnow(),
                ),
            )

    # -- deeper-inspection regions -----------------------------------------
    def record_region(
        self,
        visual_run_id: str,
        run_id: str,
        *,
        page_uid: str | None,
        task_id: int | None,
        observation_id: int | None,
        source: str,
        reason: str | None,
        pdf_rect: list | None,
        image_rect: list | None,
        status: str,
    ) -> int:
        pdf = list(pdf_rect) + [None] * (4 - len(pdf_rect)) if pdf_rect else [None] * 4
        img = list(image_rect) + [None] * (4 - len(image_rect)) if image_rect else [None] * 4
        now = utcnow()
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_regions (visual_run_id, run_id, page_uid, task_id,
                    observation_id, source, reason, pdf_x0, pdf_y0, pdf_x1, pdf_y1,
                    image_x0, image_y0, image_x1, image_y1, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    visual_run_id, run_id, page_uid, task_id, observation_id, source,
                    reason, pdf[0], pdf[1], pdf[2], pdf[3],
                    img[0], img[1], img[2], img[3], status, now, now,
                ),
            )
            return int(cur.lastrowid)

    def list_regions(self, visual_run_id: str, *, status: str | None = None) -> list:
        sql = "SELECT * FROM visual_regions WHERE visual_run_id = ?"
        params: list = [visual_run_id]
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY region_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def region_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM visual_regions WHERE visual_run_id = ? GROUP BY status",
            (visual_run_id,),
        ).fetchall()
        return {r["status"]: int(r["n"]) for r in rows}

    # -- coverage -----------------------------------------------------------
    def set_coverage(
        self, visual_run_id: str, run_id: str, scope_kind: str, scope_key: str,
        status: str, detail: dict | None = None,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO visual_coverage (visual_run_id, run_id, scope_kind, scope_key,
                    status, detail_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(visual_run_id, scope_kind, scope_key) DO UPDATE SET
                    status = excluded.status, detail_json = excluded.detail_json,
                    updated_at = excluded.updated_at
                """,
                (visual_run_id, run_id, scope_kind, scope_key, status, _json(detail), utcnow()),
            )

    def coverage_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM visual_coverage WHERE visual_run_id = ? GROUP BY status",
            (visual_run_id,),
        ).fetchall()
        return {r["status"]: int(r["n"]) for r in rows}

    def list_coverage(self, visual_run_id: str, scope_kind: str | None = None) -> list:
        sql = "SELECT * FROM visual_coverage WHERE visual_run_id = ?"
        params: list = [visual_run_id]
        if scope_kind:
            sql += " AND scope_kind = ?"
            params.append(scope_kind)
        sql += " ORDER BY scope_kind, scope_key"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    # -- observations reads -------------------------------------------------
    def list_observations(
        self, visual_run_id: str, *, page_uid: str | None = None,
        observation_type: str | None = None,
    ) -> list:
        sql = "SELECT * FROM visual_observations WHERE visual_run_id = ?"
        params: list = [visual_run_id]
        if page_uid:
            sql += " AND page_uid = ?"
            params.append(page_uid)
        if observation_type:
            sql += " AND observation_type = ?"
            params.append(observation_type)
        sql += " ORDER BY observation_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def observation_counts(self, visual_run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT observation_type, COUNT(*) n FROM visual_observations "
            "WHERE visual_run_id = ? GROUP BY observation_type",
            (visual_run_id,),
        ).fetchall()
        return {r["observation_type"]: int(r["n"]) for r in rows}

    def count_accepted_observations(self, visual_run_id: str) -> int:
        row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ? "
            "AND validation_status NOT IN ('rejected','schema_error')",
            (visual_run_id,),
        ).fetchone()
        return int(row["n"]) if row else 0

    def list_structured_observations(
        self,
        visual_run_id: str,
        *,
        page_uid: str | None = None,
        comparison_group: str | None = None,
        comparison_role: str | None = None,
    ) -> list:
        """Structured observations persisted for a comparison side (Phase 4D.1).

        Only observations that carry a structured comparison group are returned;
        quarantined/rejected rows are excluded so a fabricated value can never be
        reused as comparison evidence.
        """
        sql = (
            "SELECT * FROM visual_observations WHERE visual_run_id = ? "
            "AND comparison_group IS NOT NULL "
            "AND validation_status NOT IN "
            "('rejected','schema_error','quarantined_unverified_identifier',"
            "'overview_only_small_text','incomplete_output')"
        )
        params: list = [visual_run_id]
        if page_uid:
            sql += " AND page_uid = ?"
            params.append(page_uid)
        if comparison_group:
            sql += " AND comparison_group = ?"
            params.append(comparison_group)
        if comparison_role:
            sql += " AND comparison_role = ?"
            params.append(comparison_role)
        sql += " ORDER BY observation_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()


__all__ = ["VisualStore"]
