/** Shared UI fragments: badges, modal, confirm, empty states, toasts. */

import { dismissToast, on, state, type Toast } from "../state";
import { t, vocab } from "../i18n";
import { h, icon, mount } from "../dom";

export function badge(text: string, cls = "plain"): HTMLElement {
  return h("span", { class: `badge ${cls}`, text });
}

export function severityBadge(severity: string | null | undefined): HTMLElement {
  const s = severity || "inquiry";
  return badge(vocab("severity", s), `sev-${s}`);
}

export function reviewStatusBadge(status: string | null | undefined): HTMLElement {
  const s = status || "unreviewed";
  return badge(vocab("reviewStatus", s), `status-${s}`);
}

export function confidenceBadge(confidence: string | null | undefined): HTMLElement {
  return badge(vocab("confidence", confidence || ""), "plain");
}

export function categoryBadge(category: string | null | undefined): HTMLElement {
  return badge(vocab("category", category || ""), "plain");
}

export function locationBadge(status: string | null | undefined): HTMLElement {
  const s = status || "sheet_only";
  return badge(vocab("location", s), `loc-${s}`);
}

export function runStatusBadge(status: string | null | undefined): HTMLElement {
  const s = status || "unknown";
  const cls =
    s === "completed"
      ? "status-accepted"
      : s === "failed"
        ? "status-rejected"
        : s === "running"
          ? "status-open"
          : s === "paused" || s === "pausing" || s === "stopped" || s === "interrupted" || s === "partial"
            ? "status-open"
            : "status-unreviewed";
  return badge(vocab("runStatus", s), cls);
}

export function emptyState(
  iconName: string,
  title: string,
  body: string,
  action?: HTMLElement,
): HTMLElement {
  return h(
    "div",
    { class: "empty" },
    h("div", { class: "empty-icon" }, icon(iconName, 24)),
    h("h3", { text: title }),
    h("p", { text: body }),
    action ?? null,
  );
}

// ---------------------------------------------------------------------------
// Modal & confirm
// ---------------------------------------------------------------------------

export interface ModalOptions {
  title: string;
  body: Node;
  footer?: Node;
  wide?: boolean;
  onClose?: () => void;
}

export function openModal(options: ModalOptions): () => void {
  const overlay = h("div", { class: "overlay" });
  const close = () => {
    overlay.remove();
    document.removeEventListener("keydown", onKey);
    options.onClose?.();
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape") close();
  };
  const modal = h(
    "div",
    {
      class: `modal${options.wide ? " wide" : ""}`,
      attrs: { role: "dialog", "aria-modal": "true" },
    },
    h(
      "div",
      { class: "modal-head" },
      h("h2", { text: options.title }),
      h(
        "button",
        { class: "btn ghost icon-only", title: t("common.close"), on: { click: close } },
        icon("close"),
      ),
    ),
    h("div", { class: "modal-body" }, options.body),
    options.footer ? h("div", { class: "modal-foot" }, options.footer) : null,
  );
  overlay.appendChild(modal);
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) close();
  });
  document.addEventListener("keydown", onKey);
  document.body.appendChild(overlay);
  return close;
}

export function confirmDialog(opts: {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
}): Promise<boolean> {
  return new Promise((resolve) => {
    const body = h("p", { text: opts.message, style: { fontSize: "13.5px" } });
    let closed = false;
    const finish = (value: boolean) => {
      if (closed) return;
      closed = true;
      close();
      resolve(value);
    };
    const footer = h(
      "div",
      { class: "row" },
      h("button", {
        class: "btn",
        text: t("common.cancel"),
        on: { click: () => finish(false) },
      }),
      h("button", {
        class: `btn ${opts.danger ? "danger" : "primary"}`,
        text: opts.confirmLabel,
        on: { click: () => finish(true) },
      }),
    );
    const close = openModal({
      title: opts.title,
      body,
      footer,
      onClose: () => finish(false),
    });
  });
}

// ---------------------------------------------------------------------------
// Toast host
// ---------------------------------------------------------------------------

function toastNode(toast: Toast): HTMLElement {
  return h(
    "div",
    { class: `toast ${toast.kind}`, attrs: { role: "status" } },
    icon(toast.kind === "error" ? "alert" : toast.kind === "success" ? "check" : "info", 16),
    h("div", { text: toast.message }),
    h(
      "button",
      {
        class: "toast-close",
        title: t("common.close"),
        on: { click: () => dismissToast(toast.id) },
      },
      icon("close", 14),
    ),
  );
}

export function mountToastHost(container: HTMLElement): void {
  container.className = "toasts";
  const render = () => mount(container, ...state.toasts.map(toastNode));
  render();
  on("toasts", render);
}
