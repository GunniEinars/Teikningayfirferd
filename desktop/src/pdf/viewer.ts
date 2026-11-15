/**
 * Integrated PDF.js viewer pane with evidence overlay.
 *
 * Renders original local PDF drawings bundled with pdfjs-dist (never a CDN or
 * hosted viewer) and draws evidence locations in the exact page/viewport frame
 * reported by the engine's Evidence Locator contract. Each pane is fully
 * independent: page, zoom, rotation and evidence navigation do not assume any
 * shared scale between the source and target drawings.
 */

import * as pdfjsLib from "pdfjs-dist";
import type { PDFDocumentProxy, PageViewport } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

import type { EvidenceSide, Frame, Rect } from "../types";
import { api, errorMessage } from "../api";
import { t } from "../i18n";
import { clear, h, icon } from "../dom";

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

const MIN_SCALE = 0.1;
const MAX_SCALE = 8;

/**
 * Minimum evidence focus box (PDF points). Native point anchors and tiny
 * evidence rectangles are "approximate location" markers; focusing them
 * without a floor would zoom to a few pixels. They are expanded around their
 * centre to this minimum before the focus scale is computed.
 */
export const EVIDENCE_MIN_FOCUS_PT = 120;

/**
 * Expand a tiny evidence rectangle around its centre.
 *
 * A rectangle is too small to read when either side is below one third of the
 * minimum (40 pt for the default 120 pt minimum). The returned box is at least
 * `minPt` on the small axes and preserves any larger axis. Coordinates are
 * normalised, and the printed value is never involved.
 */
export function expandFocusRect(rect: Rect, minPt: number = EVIDENCE_MIN_FOCUS_PT): Rect {
  const x0 = Math.min(rect.x0, rect.x1);
  const x1 = Math.max(rect.x0, rect.x1);
  const y0 = Math.min(rect.y0, rect.y1);
  const y1 = Math.max(rect.y0, rect.y1);
  const width = x1 - x0;
  const height = y1 - y0;
  if (width >= minPt / 3 && height >= minPt / 3) {
    return { ...rect, x0, y0, x1, y1, width, height };
  }
  const cx = (x0 + x1) / 2;
  const cy = (y0 + y1) / 2;
  const halfW = Math.max(width / 2, minPt / 2);
  const halfH = Math.max(height / 2, minPt / 2);
  return {
    x0: cx - halfW,
    y0: cy - halfH,
    x1: cx + halfW,
    y1: cy + halfH,
    width: halfW * 2,
    height: halfH * 2,
  };
}

function num(v: number | null | undefined, fallback = 0): number {
  return typeof v === "number" && Number.isFinite(v) ? v : fallback;
}

/** Convert a top-left-origin engine rectangle to pdf.js PDF user-space points. */
function rectToUser(rect: Rect, frame: Frame): [number, number, number, number] {
  const pageRect = frame.page_rect ?? null;
  const crop = frame.cropbox ?? null;
  const rectX0 = num(pageRect?.[0]);
  const rectY0 = num(pageRect?.[1]);
  const cropX0 = num(crop?.[0], rectX0);
  const cropY1 = num(crop?.[3], num(pageRect?.[3]));
  const ux0 = cropX0 + (rect.x0 - rectX0);
  const uy0 = cropY1 - (rect.y0 - rectY0);
  const ux1 = cropX0 + (rect.x1 - rectX0);
  const uy1 = cropY1 - (rect.y1 - rectY0);
  return [ux0, uy0, ux1, uy1];
}

function pointToUser(x: number, y: number, frame: Frame): [number, number] {
  const pageRect = frame.page_rect ?? null;
  const crop = frame.cropbox ?? null;
  const rectX0 = num(pageRect?.[0]);
  const rectY0 = num(pageRect?.[1]);
  const cropX0 = num(crop?.[0], rectX0);
  const cropY1 = num(crop?.[3], num(pageRect?.[3]));
  return [cropX0 + (x - rectX0), cropY1 - (y - rectY0)];
}

export interface PdfPaneOptions {
  title: string;
  role: "source" | "target";
  onStatus?: (status: string) => void;
}

/**
 * Release a pdf.js document.
 *
 * pdfjs-dist v6 no longer exposes `PDFDocumentProxy.destroy()`; the document's
 * worker is released through `loadingTask.destroy()`. Calling the removed
 * method threw a TypeError, which aborted pane clearing and left the previous
 * drawing (and its evidence overlay) on screen when switching findings. This is
 * the single place a document is torn down.
 */
function disposeDocument(doc: PDFDocumentProxy | null): void {
  if (!doc) return;
  try {
    const task = (
      doc as unknown as { loadingTask?: { destroy?: () => Promise<void> } }
    ).loadingTask;
    const result = task?.destroy?.();
    if (result && typeof result.catch === "function") {
      void result.catch(() => undefined);
    }
  } catch {
    /* already destroyed or worker gone */
  }
}

export class PdfPane {
  readonly el: HTMLElement;
  private readonly wrap: HTMLElement;
  private readonly stage: HTMLElement;
  private readonly canvas: HTMLCanvasElement;
  private readonly overlay: HTMLElement;
  private readonly placeholder: HTMLElement;
  private readonly loader: HTMLElement;
  private readonly titleEl: HTMLElement;
  private readonly subEl: HTMLElement;
  private readonly pageInput: HTMLInputElement;
  private readonly pageTotal: HTMLElement;
  private readonly zoomLabel: HTMLElement;

  private doc: PDFDocumentProxy | null = null;
  private pageNum = 1;
  private pages = 0;
  private scale = 1;
  private userRotation = 0;
  private fitMode: "none" | "page" | "width" = "page";
  private evidence: EvidenceSide[] = [];
  private activeIndex = 0;
  private renderToken = 0;
  private renderTask: { cancel: () => void; promise: Promise<unknown> } | null = null;
  private loadToken = 0;
  private projectId: string | null = null;
  private relPath: string | null = null;
  private destroyed = false;

  constructor(private opts: PdfPaneOptions) {
    this.titleEl = h("div", { class: "pane-title", attrs: { title: opts.title } }, icon(opts.role === "source" ? "file" : "link", 15), h("span", { class: "pane-title-text", text: opts.title }));
    this.subEl = h("div", { class: "pane-sub" });

    this.pageInput = h("input", {
      class: "pdf-page-input",
      attrs: { type: "text", inputmode: "numeric", "aria-label": t("review.page") },
      on: {
        change: () => this.gotoPage(parseInt(this.pageInput.value, 10) || 1),
        keydown: (e) => {
          if ((e as KeyboardEvent).key === "Enter") {
            (e.target as HTMLInputElement).blur();
          }
        },
      },
    }) as HTMLInputElement;
    this.pageTotal = h("span", { class: "pane-sub", text: "/ –" });
    this.zoomLabel = h("span", { class: "pdf-zoom-value", text: "100%" });

    const toolbar = h(
      "div",
      { class: "pdf-toolbar" },
      this.titleEl,
      this.subEl,
      h("div", { class: "spacer" }),
      h("button", { class: "btn ghost icon-only", title: t("review.location.prev"), on: { click: () => this.gotoPage(this.pageNum - 1) } }, icon("chevronLeft", 16)),
      this.pageInput,
      this.pageTotal,
      h("button", { class: "btn ghost icon-only", title: t("review.location.next"), on: { click: () => this.gotoPage(this.pageNum + 1) } }, icon("chevronRight", 16)),
      h("button", { class: "btn ghost icon-only", title: t("review.zoom.out"), on: { click: () => this.zoomBy(1 / 1.25) } }, icon("zoomOut", 16)),
      this.zoomLabel,
      h("button", { class: "btn ghost icon-only", title: t("review.zoom.in"), on: { click: () => this.zoomBy(1.25) } }, icon("zoomIn", 16)),
      h("button", { class: "btn ghost icon-only", title: t("review.zoom.fitPage"), on: { click: () => this.setFit("page") } }, icon("fitPage", 16)),
      h("button", { class: "btn ghost icon-only", title: t("review.zoom.fitWidth"), on: { click: () => this.setFit("width") } }, icon("fitWidth", 16)),
      h("button", { class: "btn ghost icon-only", title: t("review.rotate"), on: { click: () => this.rotate() } }, icon("rotate", 16)),
    );

    this.canvas = h("canvas", { class: "pdf-canvas" }) as HTMLCanvasElement;
    this.overlay = h("div", { class: "pdf-overlay" });
    this.stage = h("div", { class: "pdf-stage" }, this.canvas, this.overlay);
    this.placeholder = h("div", { class: "pdf-placeholder" });
    this.loader = h("div", { class: "pdf-loader", attrs: { hidden: "true" } }, h("span", { class: "spinner" }));
    this.wrap = h("div", { class: "pdf-canvas-wrap" }, this.stage, this.placeholder, this.loader);

    this.el = h("div", { class: "pdf-viewer" }, toolbar, this.wrap);

    this.showPlaceholder(t("review.noFinding"), t("review.noDrawings"));
    if (typeof ResizeObserver !== "undefined") {
      let fitTimer: number | null = null;
      const ro = new ResizeObserver(() => {
        if (this.fitMode === "none") return;
        if (fitTimer !== null) window.clearTimeout(fitTimer);
        fitTimer = window.setTimeout(() => {
          fitTimer = null;
          void this.applyFit();
        }, 80);
      });
      ro.observe(this.wrap);
    }
  }

  // -- public API ---------------------------------------------------------

  async load(projectId: string, relPath: string): Promise<void> {
    if (!relPath) {
      this.clearDoc();
      this.showPlaceholder(t("review.pdf.notFound"), t("review.noDrawings"));
      return;
    }
    if (this.projectId === projectId && this.relPath === relPath && this.doc) {
      return; // already loaded
    }
    // Generation guard: a newer load() or a clearDoc() invalidates this one, so
    // a slow overlapping request can never resurrect a document after the pane
    // has moved on (rapid switching between findings).
    const token = ++this.loadToken;
    this.projectId = projectId;
    this.relPath = relPath;
    this.setLoading(true);
    clear(this.placeholder);
    this.placeholder.setAttribute("hidden", "true");
    try {
      const bytes = await api.readSourcePdf(projectId, relPath);
      if (this.destroyed || token !== this.loadToken) return;
      const task = pdfjsLib.getDocument({
        data: new Uint8Array(bytes),
        // Imported PDFs are untrusted. pdf.js 6 no longer exposes an eval
        // option (the eval-based path is gone; the CSP also forbids eval), so
        // the remaining hardening is to disable streaming/auto-fetch: the bytes
        // are already fully supplied and no range request should be attempted.
        disableAutoFetch: true,
        disableStream: true,
      });
      const doc = await task.promise;
      if (this.destroyed || token !== this.loadToken) {
        disposeDocument(doc);
        return;
      }
      this.doc = doc;
      this.pages = doc.numPages;
      this.pageNum = Math.min(Math.max(1, this.pageNum), this.pages || 1);
      this.pageTotal.textContent = `/ ${this.pages}`;
      this.subEl.textContent = relPath;
      this.opts.onStatus?.("loaded");
      if (this.fitMode !== "none") {
        this.scale = await this.computeFit(this.fitMode);
      }
      if (this.destroyed || token !== this.loadToken) return;
      await this.render();
      this.updateToolbar();
    } catch (err) {
      if (this.destroyed || token !== this.loadToken) return;
      this.clearDoc();
      this.showPlaceholder(t("review.pdf.error"), errorMessage(err));
      this.opts.onStatus?.("error");
    } finally {
      if (token === this.loadToken) this.setLoading(false);
    }
  }

  /** Provide all evidence locations for this side; the active one is emphasised. */
  setEvidence(locations: EvidenceSide[], activeIndex: number): void {
    this.evidence = locations ?? [];
    this.activeIndex = Math.max(0, Math.min(activeIndex, this.evidence.length - 1));
    if (this.doc) void this.render();
  }

  /** Navigate to the page of the active evidence location and re-draw. */
  async focusActive(): Promise<void> {
    const ev = this.evidence[this.activeIndex];
    if (!ev) return;
    const pageIndex = num(ev.page_index, 0);
    const target = pageIndex + 1; // contract page_index is 0-based
    if (target !== this.pageNum && target >= 1 && target <= this.pages) {
      this.pageNum = target;
    }
    if (this.doc) {
      await this.render();
      this.updateToolbar();
    }
  }

  /**
   * Navigate to the evidence page and zoom/scroll so the active evidence
   * rectangle is actually readable. `focusActive()` intentionally only changes
   * the page and keeps the caller's fit mode; view-reference navigation needs
   * the printed callout/detail band to be legible without manual hunting.
   */
  async focusEvidence(): Promise<void> {
    try {
      await this.focusEvidenceInner();
    } catch {
      // A cancelled/failed page fetch must not leave an unhandled rejection.
      try {
        await this.focusActive();
      } catch {
        /* the pane keeps its last honest state */
      }
    }
  }

  private async focusEvidenceInner(): Promise<void> {
    const ev = this.evidence[this.activeIndex];
    if (!ev?.location) {
      await this.focusActive();
      return;
    }
    const pageIndex = num(ev.page_index, 0);
    const target = pageIndex + 1;
    if (target !== this.pageNum && target >= 1 && target <= this.pages) {
      this.pageNum = target;
    }
    if (!this.doc) return;
    const page = await this.doc.getPage(this.pageNum);
    const rotation = (((page.rotate + this.currentRotation()) % 360) + 360) % 360;
    const base = page.getViewport({ scale: 1, rotation });
    const loc = ev.location;
    const frame = ev.frame || {};
    // A native point anchor carries no verified bounding box. Treat it as a
    // degenerate rectangle so the same expand/centre path can focus the
    // approximate location without zooming to a few pixels. Evidence with
    // neither a rect nor a point (sheet-only) still falls back to a page change.
    const focusRect: Rect | null = loc.rect
      ? expandFocusRect(loc.rect, EVIDENCE_MIN_FOCUS_PT)
      : loc.point
        ? expandFocusRect(
            {
              x0: loc.point.x,
              y0: loc.point.y,
              x1: loc.point.x,
              y1: loc.point.y,
              width: 0,
              height: 0,
            },
            EVIDENCE_MIN_FOCUS_PT,
          )
        : null;
    if (focusRect) {
      const [ux0, uy0, ux1, uy1] = rectToUser(focusRect, frame);
      const p1 = base.convertToViewportPoint(ux0, uy0);
      const p2 = base.convertToViewportPoint(ux1, uy1);
      const width = Math.max(4, Math.abs(p2[0] - p1[0]));
      const height = Math.max(4, Math.abs(p2[1] - p1[1]));
      const availW = Math.max(120, this.wrap.clientWidth - 48);
      const availH = Math.max(120, this.wrap.clientHeight - 48);
      const fit = Math.min(availW / width, availH / height) * 0.82;
      this.scale = Math.max(MIN_SCALE, Math.min(4, fit));
      this.fitMode = "none";
      await this.render();
      const vp = page.getViewport({ scale: this.scale, rotation });
      const q1 = vp.convertToViewportPoint(ux0, uy0);
      const q2 = vp.convertToViewportPoint(ux1, uy1);
      const left = Math.min(q1[0], q2[0]);
      const top = Math.min(q1[1], q2[1]);
      const right = Math.max(q1[0], q2[0]);
      const bottom = Math.max(q1[1], q2[1]);
      // The stage is the positioned scroll content and carries its own margin
      // (centred horizontally, 18 pt vertically in the current layout). The
      // viewport point is relative to the stage, so counting the stage offset
      // is required for the evidence centre to land on the visible centre.
      const stageOffsetX = this.stage.offsetLeft;
      const stageOffsetY = this.stage.offsetTop;
      this.wrap.scrollLeft = Math.max(
        0,
        stageOffsetX + (left + right) / 2 - this.wrap.clientWidth / 2,
      );
      this.wrap.scrollTop = Math.max(
        0,
        stageOffsetY + (top + bottom) / 2 - this.wrap.clientHeight / 2,
      );
      this.updateToolbar();
    } else {
      await this.focusActive();
    }
  }

    clearDoc(): void {
      // Invalidate any in-flight load so it cannot repopulate a cleared pane.
      this.loadToken++;
      this.projectId = null;
      this.relPath = null;
    if (this.renderTask) {
      try {
        this.renderTask.cancel();
      } catch {
        /* already finished */
      }
      this.renderTask = null;
    }
    if (this.doc) {
      const doc = this.doc;
      this.doc = null;
      disposeDocument(doc);
    }
    this.renderToken++;
    const ctx = this.canvas.getContext("2d");
    if (ctx) ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    clear(this.overlay);
    this.pages = 0;
    this.subEl.textContent = "";
    this.setLoading(false);
  }

  /** Clear the document and show an explicit, honest placeholder message. */
  showEmpty(big: string, small: string): void {
    this.clearDoc();
    this.showPlaceholder(big, small);
  }

  /** Recompute fit after the pane becomes visible (e.g. on view switch). */
  refit(): void {
    if (this.fitMode !== "none") void this.applyFit();
    else if (this.doc) void this.render();
  }

  destroy(): void {
    this.destroyed = true;
    this.clearDoc();
  }

  // -- internals ----------------------------------------------------------

  private showPlaceholder(big: string, small: string): void {
    clear(this.placeholder);
    this.placeholder.appendChild(h("div", { class: "big", text: big }));
    if (small) this.placeholder.appendChild(h("div", { class: "small", text: small }));
    this.placeholder.removeAttribute("hidden");
  }

  private setLoading(active: boolean): void {
    if (active) this.loader.removeAttribute("hidden");
    else this.loader.setAttribute("hidden", "true");
  }

  private currentRotation(): number {
    return this.userRotation;
  }

  private async render(): Promise<void> {
    if (!this.doc) return;
    const token = ++this.renderToken;
    // Cancel any in-flight canvas render: pdf.js refuses a second concurrent
    // render() on the same canvas, which would otherwise abort the new draw
    // before the evidence overlay is refreshed (leaving a stale highlight).
    if (this.renderTask) {
      try {
        this.renderTask.cancel();
      } catch {
        /* already finished */
      }
      this.renderTask = null;
    }
    let page;
    try {
      page = await this.doc.getPage(this.pageNum);
    } catch {
      return;
    }
    if (token !== this.renderToken || this.destroyed) return;
    const dpr = window.devicePixelRatio || 1;
    const rotation = (((page.rotate + this.currentRotation()) % 360) + 360) % 360;
    const viewport = page.getViewport({ scale: this.scale, rotation });
    const w = Math.floor(viewport.width);
    const hgt = Math.floor(viewport.height);
    this.stage.style.width = `${w}px`;
    this.stage.style.height = `${hgt}px`;
    this.canvas.width = Math.floor(viewport.width * dpr);
    this.canvas.height = Math.floor(viewport.height * dpr);
    this.canvas.style.width = `${w}px`;
    this.canvas.style.height = `${hgt}px`;
    const ctx = this.canvas.getContext("2d", { alpha: false });
    if (!ctx) return;
    ctx.save();
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.restore();
    // The evidence overlay is independent of the canvas pixel render, so it is
    // refreshed before the (cancellable) page render. This guarantees the
    // highlight always matches the active evidence even if the canvas render is
    // superseded or cancelled during rapid navigation.
    this.drawOverlay(viewport);
    try {
      const task = page.render({
        canvasContext: ctx,
        viewport,
        transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined,
        canvas: this.canvas,
      });
      this.renderTask = task as unknown as {
        cancel: () => void;
        promise: Promise<unknown>;
      };
      await task.promise;
    } catch {
      return;
    }
    this.renderTask = null;
    if (token !== this.renderToken || this.destroyed) return;
    this.updateToolbar();
  }

  private drawOverlay(viewport: PageViewport): void {
    clear(this.overlay);
    this.evidence.forEach((ev, index) => {
      const loc = ev.location;
      if (!loc) return;
      const active = index === this.activeIndex;
      const opacity = active ? "1" : "0.45";
      if (loc.rect) {
        const [ux0, uy0, ux1, uy1] = rectToUser(loc.rect, ev.frame || {});
        const p1 = viewport.convertToViewportPoint(ux0, uy0);
        const p2 = viewport.convertToViewportPoint(ux1, uy1);
        const left = Math.min(p1[0], p2[0]);
        const top = Math.min(p1[1], p2[1]);
        const width = Math.abs(p2[0] - p1[0]);
        const height = Math.abs(p2[1] - p1[1]);
        const cls =
          "evidence-box" +
          (loc.status === "approximate" ? " approximate" : "") +
          (active ? " pulse" : "");
        const box = h("div", {
          class: cls,
          style: {
            left: `${left}px`,
            top: `${top}px`,
            width: `${Math.max(4, width)}px`,
            height: `${Math.max(4, height)}px`,
            opacity,
          },
        });
        if (active) {
          box.appendChild(
            h("span", {
              class: "evidence-label",
              text: t("review.location.navigator", { n: index + 1, total: this.evidence.length }),
              style: { left: "0", top: "-4px" },
            }),
          );
        }
        this.overlay.appendChild(box);
      } else if (loc.point) {
        const [ux, uy] = pointToUser(loc.point.x, loc.point.y, ev.frame || {});
        const p = viewport.convertToViewportPoint(ux, uy);
        this.overlay.appendChild(
          h("div", {
            class: "evidence-marker",
            style: { left: `${p[0]}px`, top: `${p[1]}px`, opacity },
          }),
        );
      }
    });
  }

  private updateToolbar(): void {
    this.pageInput.value = String(this.pageNum);
    this.zoomLabel.textContent = `${Math.round(this.scale * 100)}%`;
  }

  private async computeFit(mode: "page" | "width"): Promise<number> {
    if (!this.doc) return this.scale;
    const page = await this.doc.getPage(this.pageNum);
    const rotation = (((page.rotate + this.currentRotation()) % 360) + 360) % 360;
    const vp = page.getViewport({ scale: 1, rotation });
    const pad = 40;
    const availW = Math.max(80, this.wrap.clientWidth - pad);
    const availH = Math.max(80, this.wrap.clientHeight - pad);
    const scale = mode === "width" ? availW / vp.width : Math.min(availW / vp.width, availH / vp.height);
    return Math.max(MIN_SCALE, Math.min(MAX_SCALE, scale));
  }

  private async applyFit(): Promise<void> {
    if (this.fitMode === "none") return;
    this.scale = await this.computeFit(this.fitMode);
    await this.render();
  }

  private setFit(mode: "page" | "width" | "none"): void {
    this.fitMode = mode;
    if (mode === "none") {
      this.updateToolbar();
      return;
    }
    void this.applyFit();
  }

  private zoomBy(factor: number): void {
    this.fitMode = "none";
    this.scale = Math.max(MIN_SCALE, Math.min(MAX_SCALE, this.scale * factor));
    void this.render();
  }

  private rotate(): void {
    this.userRotation = (this.userRotation + 90) % 360;
    if (this.fitMode !== "none") void this.applyFit();
    else void this.render();
  }

  private async gotoPage(n: number): Promise<void> {
    if (!this.doc) return;
    const target = Math.max(1, Math.min(this.pages || 1, n));
    if (target === this.pageNum) {
      this.updateToolbar();
      return;
    }
    this.pageNum = target;
    await this.render();
  }
}
